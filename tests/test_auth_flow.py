import os
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from app.main import app
from app.models import Base
from database.db import engine


pytestmark = pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"),
    reason="TEST_DATABASE_URL is required for auth integration tests",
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


async def test_auth_flow_register_login_me_refresh_logout():
    email = f"user-{uuid.uuid4().hex}@example.com"
    password = "StrongPass1"

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        register_response = await client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password},
        )
        assert register_response.status_code == 201
        assert register_response.json()["email"] == email

        duplicate_response = await client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password},
        )
        assert duplicate_response.status_code == 400

        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": email, "password": password},
        )
        assert login_response.status_code == 200
        tokens = login_response.json()
        access_token = tokens["access_token"]
        refresh_token = tokens["refresh_token"]

        me_response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert me_response.status_code == 200
        assert me_response.json()["email"] == email

        refresh_response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert refresh_response.status_code == 200
        refreshed_tokens = refresh_response.json()

        reused_refresh_response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert reused_refresh_response.status_code == 401

        logout_response = await client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {refreshed_tokens['access_token']}"},
            json={"refresh_token": refreshed_tokens["refresh_token"]},
        )
        assert logout_response.status_code == 200

        revoked_me_response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {refreshed_tokens['access_token']}"},
        )
        assert revoked_me_response.status_code == 401
