import traceback

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logger import logger


SENSITIVE_FIELDS = {
    "password",
    "old_password",
    "new_password",
    "refresh_token",
    "access_token",
    "token",
}


def _redact_sensitive(value):
    if isinstance(value, dict):
        return {
            key: "***REDACTED***" if key in SENSITIVE_FIELDS else _redact_sensitive(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact_sensitive(item) for item in value]
    return value


class AppException(Exception):
    code = "APP_ERROR"

    def __init__(self, detail: str, code: str | None = None):
        self.detail = detail
        self.code = code or self.code


class NotFoundError(AppException):
    code = "NOT_FOUND"


class BadRequestError(AppException):
    code = "BAD_REQUEST"


class PermissionError(AppException):
    code = "FORBIDDEN"


class UnauthorizedError(AppException):
    code = "UNAUTHORIZED"


async def app_exception_handler(request: Request, exc: AppException):
    status_code = 400
    headers = None
    if isinstance(exc, NotFoundError):
        status_code = 404
    elif isinstance(exc, PermissionError):
        status_code = 403
    elif isinstance(exc, UnauthorizedError):
        status_code = 401
        headers = {"WWW-Authenticate": "Bearer"}

    return JSONResponse(
        status_code=status_code,
        content={
            "code": exc.code,
            "detail": exc.detail,
            "request_id": getattr(request.state, "request_id", None),
        },
        headers=headers,
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning(
        f"Validation error on {request.method} {request.url.path}. "
        f"Body: {_redact_sensitive(exc.body)}. Errors: {exc.errors()}"
    )
    return JSONResponse(
        status_code=422,
        content={
            "code": "VALIDATION_ERROR",
            "detail": jsonable_encoder(exc.errors()),
            "request_id": getattr(request.state, "request_id", None),
        },
    )


async def global_exception_handler(request: Request, exc: Exception):
    logger.error(
        f"Unhandled error on {request.method} {request.url.path}:\n{traceback.format_exc()}"
    )
    return JSONResponse(
        status_code=500,
        content={
            "code": "INTERNAL_SERVER_ERROR",
            "detail": "Internal server error",
            "request_id": getattr(request.state, "request_id", None),
        },
    )
