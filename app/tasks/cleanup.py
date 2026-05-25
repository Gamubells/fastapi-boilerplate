import asyncio
from datetime import UTC, datetime

from sqlalchemy import delete

from app.core.config import settings
from app.core.logger import logger
from app.core.metrics import increment_metric
from app.models.user import BlockedToken
from database.db import async_session_maker


async def cleanup_expired_blocked_tokens() -> int:
    async with async_session_maker() as session:
        result = await session.execute(
            delete(BlockedToken).where(BlockedToken.expires_at <= datetime.now(UTC))
        )
        await session.commit()

    deleted_count = result.rowcount or 0
    if deleted_count:
        increment_metric("app_blocked_tokens_cleaned_total", amount=deleted_count)
        logger.info(f"Cleaned expired blocked tokens: {deleted_count}")

    return deleted_count


async def cleanup_blocked_tokens_task() -> None:
    while True:
        try:
            await cleanup_expired_blocked_tokens()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.error(f"Blocked token cleanup failed: {exc}")

        await asyncio.sleep(settings.TOKEN_CLEANUP_INTERVAL_SECONDS)
