from datetime import UTC, datetime

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import PermissionError, UnauthorizedError
from app.core.security import decode_app_token
from app.models.user import BlockedToken, User
from app.services.auth_service import AuthService
from database.db import get_db


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
oauth2_optional_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


async def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(db)


async def get_current_user(
    request: Request,
    token: str | None = Depends(oauth2_optional_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    auth_header = request.headers.get("Authorization")
    if auth_header and not auth_header.startswith("Bearer "):
        raise UnauthorizedError("Could not validate credentials")

    token = token or request.cookies.get("access_token")
    if not token:
        raise UnauthorizedError("Could not validate credentials")

    return await _get_user_from_token(token, db)


async def get_optional_current_user(
    request: Request,
    token: str | None = Depends(oauth2_optional_scheme),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    auth_header = request.headers.get("Authorization")
    if auth_header and not auth_header.startswith("Bearer "):
        return None

    token = token or request.cookies.get("access_token")
    if not token:
        return None

    return await _get_user_from_token(token, db)


async def _get_user_from_token(token: str, db: AsyncSession) -> User:
    try:
        payload = decode_app_token(token)
        token_type = payload.get("type")
        if token_type == "refresh" or (token_type is not None and token_type != "access"):
            raise UnauthorizedError("Expected access token")

        email: str | None = payload.get("sub")
        jti: str | None = payload.get("jti")
        if email is None or jti is None:
            raise UnauthorizedError("Could not validate credentials")

    except InvalidTokenError:
        raise UnauthorizedError("Could not validate credentials") from None

    blocked = await db.execute(
        select(BlockedToken).where(
            BlockedToken.jti == jti,
            BlockedToken.expires_at > datetime.now(UTC),
        )
    )
    if blocked.scalar_one_or_none() is not None:
        raise UnauthorizedError("Could not validate credentials")

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise UnauthorizedError("Could not validate credentials")

    iat = payload.get("iat")
    if user.password_changed_at:
        if not iat:
            raise UnauthorizedError("Password was changed. Sign in again.")

        token_issued_at = datetime.fromtimestamp(iat, tz=UTC)
        if token_issued_at < user.password_changed_at:
            raise UnauthorizedError("Password was changed. Sign in again.")

    return user


class RoleChecker:
    def __init__(self, allowed_roles: list[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, user: User = Depends(get_current_user)) -> User:
        if not any(role in self.allowed_roles for role in user.roles):
            raise PermissionError("You do not have permission to perform this action")
        return user
