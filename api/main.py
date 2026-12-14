from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.settings import get_settings

settings = get_settings()

app = FastAPI(
    title="CityPulse API",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET"],
    allow_headers=["Accept", "Content-Type"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
