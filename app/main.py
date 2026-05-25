import asyncio
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.extension import _rate_limit_exceeded_handler

from app.api.v1.endpoints import system
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import (
    AppException,
    app_exception_handler,
    global_exception_handler,
    validation_exception_handler,
)
from app.core.limiter import limiter
from app.core.logger import logger
from app.core.metrics import increment_metric
from app.core.observability import init_sentry
from app.tasks.cleanup import cleanup_blocked_tokens_task


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application starting")
    cleanup_task = asyncio.create_task(cleanup_blocked_tokens_task())
    try:
        yield
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        logger.info("Application stopped")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="0.1.0",
    lifespan=lifespan,
)

init_sentry()

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=None
    if settings.is_production
    else r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)

app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(Exception, global_exception_handler)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    request.state.request_id = request_id

    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id

    process_time = time.time() - start_time
    increment_metric(
        "app_http_requests_total",
        {
            "method": request.method,
            "path": request.url.path,
            "status": str(response.status_code),
        },
    )
    client_host = request.client.host if request.client else "unknown"
    logger.info(
        f"{request_id} | {client_host} | {request.method} {request.url.path} "
        f"| Status: {response.status_code} | Time: {process_time:.3f}s"
    )
    return response


app.include_router(system.router)
app.include_router(api_router, prefix=settings.API_V1_PREFIX)
