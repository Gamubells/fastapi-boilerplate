PROJECT_NAME ?= fastapi-boilerplate
POETRY ?= poetry
COMPOSE ?= docker compose
REVISION ?= change

.PHONY: help install up down db migrate revision test test-integration lint format check clean

help:
	@printf "Available targets:\n"
	@printf "  make install              Install dependencies\n"
	@printf "  make up                   Start db and api\n"
	@printf "  make down                 Stop compose services\n"
	@printf "  make db                   Start database only\n"
	@printf "  make migrate              Apply Alembic migrations\n"
	@printf "  make revision REVISION=x  Create Alembic revision\n"
	@printf "  make test                 Run fast tests\n"
	@printf "  make test-integration     Run auth integration tests with compose db\n"
	@printf "  make lint                 Run Ruff checks\n"
	@printf "  make format               Format code\n"
	@printf "  make check                Run lint, format check, and tests\n"
	@printf "  make clean                Remove local caches and logs\n"

install:
	$(POETRY) install

up:
	cp -n .env.example .env || true
	$(COMPOSE) up --build

down:
	$(COMPOSE) down --remove-orphans

db:
	cp -n .env.example .env || true
	$(COMPOSE) up -d --wait db

migrate: db
	$(POETRY) run alembic upgrade head

revision:
	$(POETRY) run alembic revision --autogenerate -m "$(REVISION)"

test:
	$(POETRY) run python -m pytest tests/test_system.py

test-integration: migrate
	set -a; . ./.env; set +a; TEST_DATABASE_URL="$$DATABASE_URL" $(POETRY) run python -m pytest tests/test_auth_flow.py tests/test_cleanup.py

lint:
	$(POETRY) run ruff check .

format:
	$(POETRY) run ruff format .

check:
	$(POETRY) run ruff check .
	$(POETRY) run ruff format --check .
	$(POETRY) run python -m pytest

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache logs
	find . -type d -name '__pycache__' -prune -exec rm -rf {} +
