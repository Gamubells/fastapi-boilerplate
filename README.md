# FastAPI Boilerplate

Universal backend template extracted from the FastAPI online shop project without shop-specific domain logic.

## Included

- FastAPI app factory with API version prefix
- async SQLAlchemy 2.0 + PostgreSQL
- Alembic migrations
- JWT access/refresh auth with token revocation
- users, roles, current-user dependencies
- example authenticated CRUD module: `items`
- Pydantic settings from `.env`
- centralized exceptions and request IDs
- Loguru logging
- basic Prometheus-compatible metrics endpoint
- SlowAPI rate limiting
- Docker and docker-compose
- GitHub Actions CI
- background cleanup for expired revoked tokens
- pytest/httpx smoke tests
- Ruff and pre-commit config

## Quick Start

```bash
cp .env.example .env
poetry install
docker compose up -d db
poetry run alembic upgrade head
poetry run uvicorn app.main:app --reload
```

API docs:

```text
http://localhost:8000/docs
```

Health checks:

```text
GET /ready
GET /health
```

## Makefile

```bash
make install
make up
make down
make db
make migrate
make revision REVISION="add something"
make test
make test-integration
make lint
make format
make check
make clean
```

## Docker

```bash
cp .env.example .env
docker compose up --build
```

The compose setup runs `alembic upgrade head` before starting the API.

## Tests

```bash
poetry run pytest
poetry run ruff check .
poetry run ruff format --check .
```

Fast smoke tests do not require a running database. Auth integration tests require Postgres:

```bash
make test-integration
```

## CI

GitHub Actions runs on push and pull requests:

- install dependencies with Poetry
- `ruff check .`
- `ruff format --check .`
- `alembic upgrade head` against PostgreSQL
- `python -m pytest -q`

Workflow file: `.github/workflows/ci.yml`.

## Background Tasks

The app starts a background task that periodically removes expired rows from `blocked_tokens`.
Configure the interval with:

```env
TOKEN_CLEANUP_INTERVAL_SECONDS=3600
```

## Add a Domain Module

Recommended structure:

```text
app/models/<entity>.py
app/schemas/<entity>_schemas.py
app/services/<entity>_service.py
app/api/v1/endpoints/<entity>.py
```

Then import the router in `app/api/v1/router.py` and import the model in `app/models/__init__.py` so Alembic can discover it.

The included `items` module is a minimal authenticated CRUD example:

```text
GET    /api/v1/items
POST   /api/v1/items
GET    /api/v1/items/{item_id}
PATCH  /api/v1/items/{item_id}
DELETE /api/v1/items/{item_id}
```

Create a migration after adding models:

```bash
poetry run alembic revision --autogenerate -m "add <entity>"
poetry run alembic upgrade head
```
