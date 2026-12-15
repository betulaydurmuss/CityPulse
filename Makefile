.PHONY: setup lint format test up down data fetch process models migrate load e2e

setup:
	uv sync
	npm --prefix web ci
	uv run pre-commit install

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
	npm --prefix web run lint
	npm --prefix web run format:check
	npm --prefix web run typecheck

format:
	uv run ruff check --fix .
	uv run ruff format .
	npm --prefix web run format

test:
	uv run pytest
	npm --prefix web run test

e2e:
	npm --prefix web run e2e

up:
	docker compose up --build

down:
	docker compose down

# Everything the stack needs on a clean clone: fetch and process every source,
# then train the models. `docker compose up` loads the result on first start.
data:
	uv run python -m pipeline
	$(MAKE) models

fetch:
	uv run python -m pipeline

process:
	uv run python -m pipeline --only process

models:
	uv run python -m ml.clustering
	uv run python -m ml.anomaly
	uv run python -m ml.forecasting
	uv run python -m ml.rules
	uv run python -m ml.classification

# Against the Compose database on localhost; see DB_PORT in .env.
DB_URL ?= postgresql+psycopg://citypulse:change-me@127.0.0.1:5433/citypulse

migrate:
	DATABASE_URL=$(DB_URL) uv run alembic upgrade head

load: migrate
	DATABASE_URL=$(DB_URL) uv run python -m api.load
