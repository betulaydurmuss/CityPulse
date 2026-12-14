.PHONY: setup lint format test up down data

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

up:
	docker compose up --build

down:
	docker compose down

data:
	@echo "Fetch scripts arrive in the data collection sprint."
