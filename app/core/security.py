import os
import time
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from jwt import PyJWTError
from passlib.context import CryptContext

from app.core.config import settings


pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
    bcrypt__rounds=4 if os.getenv("TESTING") == "True" else 12,
)


def _jwt_headers() -> dict[str, str]:
    return {"kid": settings.JWT_KEY_ID}


def _jwt_claims() -> dict[str, str]:
    return {"iss": settings.JWT_ISSUER, "aud": settings.JWT_AUDIENCE}


def _get_decode_key(token: str) -> str:
    header = jwt.get_unverified_header(token)
    kid = header.get("kid")
    if not kid:
        raise jwt.InvalidTokenError("JWT header does not contain kid")

    try:
        return settings.jwt_key_ring[kid]
    except KeyError:
        raise jwt.InvalidTokenError("Unknown JWT kid") from None


def decode_app_token(token: str) -> dict:
    return jwt.decode(
        token,
        _get_decode_key(token),
        algorithms=[settings.ALGORITHM],
        issuer=settings.JWT_ISSUER,
        audience=settings.JWT_AUDIENCE,
    )


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update(
        {
            **_jwt_claims(),
            "exp": expire,
            "iat": time.time(),
            "type": "access",
            "jti": uuid.uuid4().hex,
        }
    )
    return jwt.encode(
        to_encode,
        settings.jwt_signing_key,
        algorithm=settings.ALGORITHM,
        headers=_jwt_headers(),
    )


def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update(
        {
            **_jwt_claims(),
            "exp": expire,
            "iat": time.time(),
            "type": "refresh",
            "jti": uuid.uuid4().hex,
        }
    )
    return jwt.encode(
        to_encode,
        settings.jwt_signing_key,
        algorithm=settings.ALGORITHM,
        headers=_jwt_headers(),
    )


def verify_token(token: str) -> str | None:
    try:
        payload = decode_app_token(token)
        return payload.get("sub")
    except PyJWTError:
        return None
