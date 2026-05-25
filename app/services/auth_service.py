from datetime import UTC, datetime

import jwt
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, UnauthorizedError
from app.core.logger import logger
from app.core.metrics import increment_metric
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_app_token,
    get_password_hash,
    verify_password,
)
from app.models.user import BlockedToken, User
from app.schemas.user_schemas import UserCreate


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def register_user(self, user_data: UserCreate) -> User:
        email = str(user_data.email).lower()
        result = await self.db.execute(select(User).where(User.email == email))
        if result.scalar_one_or_none():
            raise BadRequestError("User with this email already exists")

        user = User(email=email, hashed_password=get_password_hash(user_data.password))
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)

        increment_metric("app_registrations_total")
        logger.info(f"User registered: {email}")
        return user

    async def authenticate_user(self, email: str, password: str) -> User | None:
        result = await self.db.execute(select(User).where(User.email == email.lower()))
        user = result.scalar_one_or_none()
        if not user or not verify_password(password, user.hashed_password):
            logger.warning(f"Failed login attempt: {email}")
            return None

        return user

    async def get_user_by_email(self, email: str) -> User | None:
        result = await self.db.execute(select(User).where(User.email == email.lower()))
        return result.scalar_one_or_none()

    async def assign_role(self, email: str, role: str) -> User:
        user = await self.get_user_by_email(email)
        if not user:
            raise BadRequestError("User with this email was not found")

        roles = list(user.roles or [])
        if role not in roles:
            roles.append(role)

        user.roles = roles
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def change_password(self, user: User, old_password: str, new_password: str) -> None:
        if not verify_password(old_password, user.hashed_password):
            raise UnauthorizedError("Invalid current password")

        user.hashed_password = get_password_hash(new_password)
        user.password_changed_at = datetime.now(UTC)
        self.db.add(user)
        await self.db.commit()

    async def logout(self, access_token: str, refresh_token: str | None = None) -> None:
        tokens_to_block = []
        for token, expected_type in ((access_token, "access"), (refresh_token, "refresh")):
            if not token:
                continue

            try:
                payload = decode_app_token(token)
            except jwt.PyJWTError:
                continue

            if payload.get("type") != expected_type or not payload.get("jti"):
                continue

            tokens_to_block.append(
                (
                    payload["jti"],
                    datetime.fromtimestamp(payload["exp"], tz=UTC),
                )
            )

        for jti, expires_at in tokens_to_block:
            stmt = (
                pg_insert(BlockedToken)
                .values(jti=jti, expires_at=expires_at)
                .on_conflict_do_nothing(index_elements=["jti"])
            )
            await self.db.execute(stmt)

        await self.db.commit()

    async def refresh_access_token(self, refresh_token: str) -> dict[str, str]:
        try:
            payload = decode_app_token(refresh_token)
        except jwt.PyJWTError:
            raise UnauthorizedError("Invalid or expired refresh token") from None

        if payload.get("type") != "refresh":
            raise UnauthorizedError("Expected refresh token")

        email = payload.get("sub")
        jti = payload.get("jti")
        if not email or not jti:
            raise UnauthorizedError("Invalid refresh token")

        user = await self.get_user_by_email(email)
        if not user:
            raise UnauthorizedError("User was not found")

        token_iat = payload.get("iat")
        if user.password_changed_at:
            if not token_iat:
                raise UnauthorizedError("Password was changed. Sign in again.")

            token_issued_at = datetime.fromtimestamp(token_iat, tz=UTC)
            if token_issued_at < user.password_changed_at:
                raise UnauthorizedError("Password was changed. Sign in again.")

        old_exp = datetime.fromtimestamp(payload["exp"], tz=UTC)
        stmt = (
            pg_insert(BlockedToken)
            .values(jti=jti, expires_at=old_exp)
            .on_conflict_do_nothing(index_elements=["jti"])
            .returning(BlockedToken.id)
        )
        result = await self.db.execute(stmt)
        inserted_id = result.scalar_one_or_none()
        await self.db.commit()
        if inserted_id is None:
            raise UnauthorizedError("Refresh token was revoked or already used")

        return {
            "access_token": create_access_token(data={"sub": user.email}),
            "refresh_token": create_refresh_token(data={"sub": user.email}),
            "token_type": "bearer",
        }
