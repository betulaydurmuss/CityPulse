FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY api ./api
COPY worker ./worker
COPY pipeline ./pipeline
COPY ml ./ml
COPY migrations ./migrations
COPY alembic.ini ./
RUN uv sync --frozen --no-dev

RUN useradd --system --uid 10001 citypulse
USER citypulse

EXPOSE 8000
# Migrations run on start so a fresh database gets its schema. --proxy-headers
# lets the rate limiter see the visitor behind nginx, which overwrites the
# header with the address it saw; the port is only reachable inside the Compose
# network.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn api.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
