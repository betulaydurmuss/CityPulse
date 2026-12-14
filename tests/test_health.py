from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_health_reports_ok() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_cors_allows_only_configured_origin() -> None:
    allowed = client.get("/api/health", headers={"Origin": "http://localhost:8080"})
    blocked = client.get("/api/health", headers={"Origin": "https://example.org"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:8080"
    assert "access-control-allow-origin" not in blocked.headers
