import os
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.models import Base
from app.models.user import BlockedToken
from app.tasks.cleanup import cleanup_expired_blocked_tokens
from database.db import async_session_maker, engine


pytestmark = pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"),
    reason="TEST_DATABASE_URL is required for cleanup integration tests",
)


@pytest.fixture(autouse=True)
async def database_schema():
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        await engine.dispose()
    except (OSError, SQLAlchemyError) as exc:
        pytest.skip(f"Postgres test database is not available: {exc}")

    yield

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


async def test_cleanup_expired_blocked_tokens_removes_only_expired_rows():
    now = datetime.now(UTC)
    async with async_session_maker() as session:
        session.add_all(
            [
                BlockedToken(jti="expired-token", expires_at=now - timedelta(seconds=1)),
                BlockedToken(jti="active-token", expires_at=now + timedelta(hours=1)),
            ]
        )
        await session.commit()

    deleted_count = await cleanup_expired_blocked_tokens()

    async with async_session_maker() as session:
        result = await session.execute(select(BlockedToken.jti).order_by(BlockedToken.jti))
        remaining_tokens = list(result.scalars().all())

    assert deleted_count == 1
    assert remaining_tokens == ["active-token"]
