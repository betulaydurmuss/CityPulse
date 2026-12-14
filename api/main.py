"""CityPulse API: read-only REST over the PostGIS database.

OpenAPI at /api/openapi.json, interactive docs at /api/docs.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import text

from api.db import Db
from api.routes import cities, models, reports, series
from api.security import limiter, security_headers
from api.settings import get_settings

settings = get_settings()

app = FastAPI(
    title="CityPulse API",
    version="1.0.0",
    summary="Turkish cities: places, air quality, clusters, unusual days and forecasts.",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET"],
    allow_headers=["Accept", "Content-Type"],
)
app.middleware("http")(security_headers)

app.include_router(cities.router)
app.include_router(series.router)
app.include_router(models.router)
app.include_router(reports.router)


@app.get("/api/health", tags=["meta"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/health/db", tags=["meta"])
def health_db(db: Db) -> dict[str, str]:
    """Checks that the database answers and the schema has been migrated."""
    version = db.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    return {"status": "ok", "schema": str(version)}
