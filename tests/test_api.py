"""API tests against a real PostGIS database.

A throwaway database is created on the server named by TEST_DATABASE_URL
(default: the Compose database on localhost:5433), migrated with Alembic and
filled with a few rows. The tests are skipped when no server answers.
"""

import os
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, insert, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from api import db as api_db
from api import tables as t
from api.settings import get_settings

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://citypulse:change-me@127.0.0.1:5433/citypulse_test",
)
SQUARE = "SRID=4326;MULTIPOLYGON((({x} {y}, {x2} {y}, {x2} {y2}, {x} {y2}, {x} {y})))"


def _square(x: float, y: float) -> str:
    return SQUARE.format(x=x, y=y, x2=x + 0.5, y2=y + 0.5)


def _seed(url: str) -> None:
    engine = create_engine(url)
    days = [date(2026, 11, 1) + timedelta(days=i) for i in range(30)]
    with engine.begin() as c:
        c.execute(
            insert(t.cities),
            [
                {
                    "plate": plate,
                    "name": name,
                    "nuts1": "TR1",
                    "is_pilot": plate in (6, 34),
                    "population": population,
                    "population_year": 2025,
                    "area_km2": 5000.0,
                    "density": population / 5000,
                    "centre": f"SRID=4326;POINT({x + 0.25} {y + 0.25})",
                    "geom": _square(x, y),
                }
                for plate, name, population, x, y in (
                    (34, "İstanbul", 15_000_000, 28.8, 41.0),
                    (6, "Ankara", 5_800_000, 32.6, 39.8),
                    (1, "Adana", 2_300_000, 35.1, 36.8),
                )
            ],
        )
        c.execute(
            insert(t.city_texts),
            [
                {
                    "plate": 34,
                    "lang": lang,
                    "title": "İstanbul",
                    "extract": f"text {lang}",
                    "url": "https://example.org",
                    "licence": "CC BY-SA 4.0",
                }
                for lang in ("tr", "en")
            ],
        )
        c.execute(
            insert(t.districts),
            [{"plate": 34, "name": "Fatih", "area_km2": 15.0, "geom": _square(28.9, 41.0)}],
        )
        c.execute(
            insert(t.pois),
            [
                {
                    "osm_type": "node",
                    "osm_id": i,
                    "plate": 34,
                    "district": "Fatih",
                    "category": "museum" if i % 2 else "cafe",
                    "name": f"Place {i}" if i < 5 else None,
                    "geom": f"SRID=4326;POINT({28.9 + i / 100} 41.01)",
                }
                for i in range(10)
            ],
        )
        c.execute(
            insert(t.city_indicators),
            [
                {
                    "plate": p,
                    "indicator": "museum_per_100k",
                    "value": v,
                    "year": 2026,
                    "source": "OpenStreetMap",
                }
                for p, v in ((34, 0.5), (6, 0.3), (1, 0.1))
            ],
        )
        c.execute(
            insert(t.air_quality_daily),
            [
                {"plate": 34, "date": d, "source": "model", "pm2_5": 10.0 + i, "european_aqi": 30.0}
                for i, d in enumerate(days)
            ],
        )
        c.execute(
            insert(t.air_quality_hourly),
            [
                {
                    "plate": 34,
                    "time": datetime(2026, 11, 30, tzinfo=UTC) - timedelta(hours=h),
                    "pm2_5": 12.0,
                }
                for h in range(48)
            ],
        )
        c.execute(
            insert(t.anomalies),
            [
                {
                    "plate": 34,
                    "date": days[3],
                    "method": "dbscan",
                    "score": 2.0,
                    "cause": "stagnant air",
                },
                {"plate": 34, "date": days[3], "method": "iqr", "score": 1.0, "cause": None},
            ],
        )
        run = c.execute(
            insert(t.model_runs).returning(t.model_runs.c.id),
            {"task": "clustering", "trained_on": date(2026, 12, 14), "summary": [], "card": "#"},
        ).scalar_one()
        c.execute(
            insert(t.clusters),
            [
                {
                    "run_id": run,
                    "plate": p,
                    "cluster": k,
                    "label_en": f"group {k}",
                    "label_tr": f"grup {k}",
                    "pc1": 0.0,
                    "pc2": 0.0,
                    "distance": 1.0,
                }
                for p, k in ((34, 0), (6, 1), (1, 1))
            ],
        )
        c.execute(
            insert(t.similar_provinces),
            [{"run_id": run, "plate": 34, "rank": 1, "similar_plate": 6, "distance": 2.0}],
        )
        origin = days[20]
        c.execute(
            insert(t.forecasts),
            [
                {
                    "plate": 34,
                    "target": "pm2_5",
                    "origin_date": origin,
                    "horizon": h,
                    "model": model,
                    "target_date": origin + timedelta(days=h),
                    "value": 20.0 + h,
                    "low": 15.0 if model == "random_forest" else None,
                    "high": 25.0 if model == "random_forest" else None,
                    "kind": "backtest",
                }
                for h in range(1, 8)
                for model in ("persistence", "random_forest")
            ],
        )
        c.execute(
            insert(t.traffic_summary),
            [{"plate": 34, "congestion_pct": 62.0, "source_url": "https://example.org"}],
        )
    engine.dispose()


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    url = make_url(TEST_URL)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
            c.execute(text(f'CREATE DATABASE "{url.database}"'))
    except OperationalError:
        pytest.skip("no PostgreSQL server for the API tests")

    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    get_settings.cache_clear()
    api_db.get_engine.cache_clear()
    try:
        command.upgrade(Config("alembic.ini"), "head")
        _seed(os.environ["DATABASE_URL"])
        from api.main import app
        from api.security import limiter

        limiter.reset()
        with TestClient(app) as test_client:
            yield test_client
    finally:
        api_db.get_engine().dispose()
        if previous is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous
        get_settings.cache_clear()
        api_db.get_engine.cache_clear()
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
        admin.dispose()


def test_health_reports_the_migrated_schema(client: TestClient) -> None:
    body = client.get("/api/health/db").json()
    assert body["status"] == "ok" and body["schema"]


def test_cities_list_and_pilot_filter(client: TestClient) -> None:
    assert [c["plate"] for c in client.get("/api/cities").json()] == [1, 6, 34]
    pilots = client.get("/api/cities", params={"pilot": "true"}).json()
    assert {c["plate"] for c in pilots} == {6, 34}
    assert pilots[0]["cluster_label_en"] == "group 1"


def test_city_detail_joins_text_rank_similar_and_traffic(client: TestClient) -> None:
    body = client.get("/api/cities/34", params={"lang": "en"}).json()
    assert body["text"]["extract"] == "text en"
    assert body["indicators"] == [
        {
            "indicator": "museum_per_100k",
            "value": 0.5,
            "year": 2026,
            "source": "OpenStreetMap",
            "rank": 1,
            "of": 3,
        }
    ]
    assert body["similar"][0]["name"] == "Ankara"
    assert body["traffic"]["congestion_pct"] == 62.0


@pytest.mark.parametrize(
    ("url", "status"),
    [
        ("/api/cities/0", 422),
        ("/api/cities/82", 422),
        ("/api/cities/abc", 422),
        ("/api/cities/34?lang=de", 422),
        ("/api/cities/1/air-quality?source=station", 404),
        ("/api/cities/6/traffic", 404),
        ("/api/cities/34/pois?category=bar", 422),
        ("/api/cities/34/pois?limit=100000", 422),
        ("/api/cities/34/pois?bbox=1,2,3,4", 422),
        ("/api/cities/34/pois?bbox=29,41,28,42", 422),
        ("/api/cities/34/air-quality?start=2026-02-01&end=2026-01-01", 422),
        ("/api/cities/34/air-quality?start=2020-01-01&end=2026-01-01", 422),
        ("/api/cities/34/air-quality/hourly?start=2026-01-01&end=2026-03-01", 422),
        ("/api/cities/34/air-quality?source=satellite", 422),
        ("/api/cities/34/forecast?target=no2", 422),
        ("/api/compare?plates=34", 422),
        ("/api/compare?plates=34,6,1,2,3,4,5", 422),
        ("/api/compare?plates=34,x", 422),
        ("/api/models/secret", 422),
    ],
)
def test_bad_parameters_are_refused(client: TestClient, url: str, status: int) -> None:
    assert client.get(url).status_code == status


def test_geojson_endpoints(client: TestClient) -> None:
    provinces = client.get("/api/map/provinces").json()
    assert provinces["type"] == "FeatureCollection" and len(provinces["features"]) == 3
    assert provinces["features"][0]["geometry"]["type"] in {"Polygon", "MultiPolygon"}
    districts = client.get("/api/cities/34/districts").json()["features"]
    assert districts[0]["properties"] == {
        "name": "Fatih",
        "area_km2": 15.0,
        "pois": 10,
        "green_m2": 0.0,
    }


def test_pois_filter_by_category_extent_and_limit(client: TestClient) -> None:
    museums = client.get("/api/cities/34/pois", params={"category": "museum"}).json()
    assert {f["properties"]["category"] for f in museums["features"]} == {"museum"}
    assert len(museums["features"]) == 5
    box = client.get("/api/cities/34/pois", params={"bbox": "28.85,40.9,28.935,41.1"}).json()
    assert len(box["features"]) == 4  # longitudes 28.90 to 28.93
    first = client.get("/api/cities/34/pois", params={"limit": 2}).json()["features"]
    assert [f["properties"]["name"] for f in first] == ["Place 0", "Place 1"]
    summary = client.get("/api/cities/34/pois/summary").json()
    assert {s["category"]: s["count"] for s in summary} == {"museum": 5, "cafe": 5}


def test_daily_series_defaults_to_the_last_90_days(client: TestClient) -> None:
    days = client.get("/api/cities/34/air-quality").json()
    assert len(days) == 30 and days[-1]["date"] == "2026-11-30"
    window = client.get(
        "/api/cities/34/air-quality", params={"start": "2026-11-10", "end": "2026-11-12"}
    ).json()
    assert [d["pm2_5"] for d in window] == [19.0, 20.0, 21.0]


def test_hourly_series_uses_local_days(client: TestClient) -> None:
    hours = client.get(
        "/api/cities/34/air-quality/hourly", params={"start": "2026-11-29", "end": "2026-11-29"}
    ).json()
    # 29 November in İstanbul (UTC+3) is 28 Nov 21:00 to 29 Nov 21:00 UTC.
    assert len(hours) == 24
    assert hours[0]["time"].startswith("2026-11-28T21:00")


def test_anomalies_filter_by_method(client: TestClient) -> None:
    assert len(client.get("/api/cities/34/anomalies").json()) == 2
    dbscan = client.get("/api/cities/34/anomalies", params={"method": "dbscan"}).json()
    assert dbscan == [
        {"date": "2026-11-04", "method": "dbscan", "score": 2.0, "cause": "stagnant air"}
    ]


def test_forecast_and_backtest(client: TestClient) -> None:
    body = client.get("/api/cities/34/forecast").json()
    assert body["kind"] == "backtest" and body["origin_date"] == "2026-11-21"
    assert [p["horizon"] for p in body["points"]] == list(range(1, 8))
    assert body["points"][0]["low"] == 15.0
    rows = client.get(
        "/api/cities/34/forecast/backtest", params={"horizon": 1, "start": "2026-11-01"}
    ).json()
    assert rows == [
        {
            "target_date": "2026-11-22",
            "actual": 31.0,
            "persistence": 21.0,
            "seasonal_naive": None,
            "linear": None,
            "ridge": None,
            "random_forest": 21.0,
            "low": 15.0,
            "high": 25.0,
        }
    ]


def test_live_forecast_wins_over_backtest(client: TestClient) -> None:
    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.begin() as c:
        c.execute(
            insert(t.forecasts),
            [
                {
                    "plate": 34,
                    "target": "pm2_5",
                    "origin_date": date(2026, 12, 14),
                    "horizon": h,
                    "model": "random_forest",
                    "target_date": date(2026, 12, 14) + timedelta(days=h),
                    "value": 9.0,
                    "kind": "live",
                }
                for h in range(1, 8)
            ],
        )
    try:
        body = client.get("/api/cities/34/forecast").json()
        assert body["kind"] == "live" and body["origin_date"] == "2026-12-14"
    finally:
        with engine.begin() as c:
            c.execute(text("DELETE FROM forecasts WHERE kind = 'live'"))
        engine.dispose()


def test_clusters_and_compare(client: TestClient) -> None:
    body = client.get("/api/clusters").json()
    assert {m["plate"]: m["cluster"] for m in body["members"]} == {1: 1, 6: 1, 34: 0}
    profile = {p["cluster"]: p["mean"] for p in body["profiles"]}
    assert profile == {0: 0.5, 1: pytest.approx(0.2)}
    rows = client.get("/api/compare", params={"plates": "34,6"}).json()
    assert [r["plate"] for r in rows] == [6, 34]


def test_report_json_in_both_languages(client: TestClient) -> None:
    tr = client.get("/api/cities/34/report", params={"lang": "tr"}).json()
    en = client.get("/api/cities/34/report", params={"lang": "en"}).json()
    assert [s["id"] for s in tr["sections"]] == [
        "summary",
        "profile",
        "strengths",
        "environment",
        "forecast",
        "sources",
    ]
    assert all(s["paragraphs"] for s in tr["sections"])
    assert tr["sections"][0]["paragraphs"][0].startswith("İstanbul için genel yaşam profili skoru")
    assert en["sections"][0]["paragraphs"][0].startswith(
        "İstanbul has an overall liveability score"
    )
    assert tr["similar"] == ["Ankara"]
    assert tr["forecast"]["live"] is False
    assert len(tr["forecast"]["points"]) == 7
    assert {s["indicator"] for s in tr["sources"]} >= {"museum_per_100k", "congestion_pct"}
    # A pilot without forecasts or air data still gets a report.
    ankara = client.get("/api/cities/6/report").json()
    assert ankara["forecast"] is None
    assert ankara["aqi"] is None


def test_report_pdf_and_limits(client: TestClient) -> None:
    from api.security import limiter

    limiter.reset()
    response = client.get("/api/cities/34/report.pdf", params={"lang": "en"})
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")
    assert response.headers["content-type"] == "application/pdf"
    assert 'filename="citypulse-istanbul-en.pdf"' in response.headers["content-disposition"]
    # Every province has a report now, not only the pilots.
    assert client.get("/api/cities/1/report").status_code == 200
    statuses = [client.get("/api/cities/34/report.pdf").status_code for _ in range(10)]
    limiter.reset()
    assert statuses[-1] == 429


def test_liveability_ranks_all_provinces(client: TestClient) -> None:
    rows = client.get("/api/liveability").json()
    assert [r["plate"] for r in rows] == sorted(
        (r["plate"] for r in rows),
        key=lambda p: -next(r["overall"] for r in rows if r["plate"] == p),
    )
    assert {r["plate"] for r in rows} == {1, 6, 34}
    assert next(r for r in rows if r["plate"] == 1)["trend"] is None


def test_traffic_profile_and_summary(client: TestClient) -> None:
    assert client.get("/api/cities/34/traffic/profile").json() == []
    assert client.get("/api/traffic/summary").json()[0]["name"] == "İstanbul"


def test_security_headers(client: TestClient) -> None:
    response = client.get("/api/cities")
    assert response.headers["content-security-policy"].startswith("default-src 'none'")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "max-age" in response.headers["strict-transport-security"]
    assert response.headers["cache-control"].startswith("public")
    assert client.get("/api/cities/0").headers["cache-control"] == "no-store"
    docs = client.get("/api/docs")
    sources = set(docs.headers["content-security-policy"].replace(";", " ").split())
    assert sources >= {"https://cdn.jsdelivr.net"}


def test_only_get_is_allowed(client: TestClient) -> None:
    assert client.post("/api/cities").status_code == 405
    preflight = client.options(
        "/api/cities",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in preflight.headers


def test_rate_limit(client: TestClient) -> None:
    from api.security import limiter

    limiter.reset()
    statuses = [client.get("/api/health").status_code for _ in range(125)]
    limiter.reset()
    assert statuses[:120] == [200] * 120
    assert statuses[-1] == 429
