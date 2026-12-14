"""Model outputs: forecasts, clusters, province comparison and model cards."""

from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text

from api.db import Db, fetch_all, fetch_one
from api.params import EndDate, Plate, StartDate, Target, date_range, pilot

router = APIRouter(prefix="/api", tags=["models"])

ForecastModel = Literal["persistence", "seasonal_naive", "linear", "ridge", "random_forest"]


class ForecastPoint(BaseModel):
    horizon: int
    target_date: date
    value: float
    low: float | None
    high: float | None


class Forecast(BaseModel):
    plate: int
    target: str
    kind: str
    origin_date: date
    points: list[ForecastPoint]


@router.get("/cities/{plate}/forecast", response_model=Forecast)
def forecast(plate: Plate, db: Db, target: Target = "pm2_5") -> dict[str, Any]:
    """The newest Random Forest forecast for the next seven days with its
    10-90% band. Live forecasts are preferred; until the worker has issued
    one, the last forecast of the test period is returned and marked
    ``backtest``."""
    pilot(plate)
    latest = fetch_one(
        db,
        text(
            """
            SELECT kind, origin_date FROM forecasts
            WHERE plate = :plate AND target = :target AND model = 'random_forest'
              AND (kind = 'live' OR horizon = 7)
            ORDER BY kind = 'live' DESC, origin_date DESC LIMIT 1
            """
        ),
        {"plate": plate, "target": target},
    )
    if latest is None:
        raise HTTPException(404, "no forecast has been issued for this city")
    points = fetch_all(
        db,
        text(
            """
            SELECT horizon, target_date, value, low, high FROM forecasts
            WHERE plate = :plate AND target = :target AND model = 'random_forest'
              AND kind = :kind AND origin_date = :origin ORDER BY horizon
            """
        ),
        {"plate": plate, "target": target, "kind": latest["kind"], "origin": latest["origin_date"]},
    )
    return {"plate": plate, "target": target, **latest, "points": points}


class BacktestDay(BaseModel):
    target_date: date
    actual: float | None
    persistence: float | None
    seasonal_naive: float | None
    linear: float | None
    ridge: float | None
    random_forest: float | None
    low: float | None
    high: float | None


@router.get("/cities/{plate}/forecast/backtest", response_model=list[BacktestDay])
def backtest(
    plate: Plate,
    db: Db,
    target: Target = "pm2_5",
    horizon: Annotated[int, Query(ge=1, le=7)] = 1,
    start: StartDate = None,
    end: EndDate = None,
) -> list[dict[str, Any]]:
    """Test-period forecasts of every model next to what happened, for one
    horizon. The test period runs from 2026-06-01 to the end of the data."""
    pilot(plate)
    period = date_range(start or date(2026, 6, 1), end)
    return fetch_all(
        db,
        text(
            """
            SELECT f.target_date,
                   CASE WHEN :target = 'pm2_5' THEN a.pm2_5 ELSE a.european_aqi END AS actual,
                   max(value) FILTER (WHERE model = 'persistence') AS persistence,
                   max(value) FILTER (WHERE model = 'seasonal_naive') AS seasonal_naive,
                   max(value) FILTER (WHERE model = 'linear') AS linear,
                   max(value) FILTER (WHERE model = 'ridge') AS ridge,
                   max(value) FILTER (WHERE model = 'random_forest') AS random_forest,
                   max(low) AS low, max(high) AS high
            FROM forecasts f
            LEFT JOIN air_quality_daily a
              ON a.plate = f.plate AND a.date = f.target_date AND a.source = 'model'
            WHERE f.plate = :plate AND f.target = :target AND f.horizon = :horizon
              AND f.kind = 'backtest' AND f.target_date BETWEEN :start AND :end
            GROUP BY f.target_date, actual ORDER BY f.target_date
            """
        ),
        {
            "plate": plate,
            "target": target,
            "horizon": horizon,
            "start": period.start,
            "end": period.end,
        },
    )


class ClusterMember(BaseModel):
    plate: int
    name: str
    cluster: int
    ward_cluster: int | None
    label_en: str | None
    label_tr: str | None
    pc1: float | None
    pc2: float | None
    distance: float | None


class ClusterProfile(BaseModel):
    cluster: int
    indicator: str
    mean: float | None
    national_mean: float | None


class Clusters(BaseModel):
    trained_on: date
    members: list[ClusterMember]
    profiles: list[ClusterProfile]


@router.get("/clusters", response_model=Clusters)
def clusters(db: Db) -> dict[str, Any]:
    """The latest K-Means grouping of the 81 provinces: each province's cluster
    and PCA position, and every cluster's mean of each indicator."""
    run = fetch_one(
        db,
        text("SELECT id, trained_on FROM model_runs WHERE task = 'clustering' ORDER BY id DESC"),
    )
    if run is None:
        raise HTTPException(404, "the clustering model has not been loaded")
    members = fetch_all(
        db,
        text(
            """
            SELECT c.plate, ci.name, c.cluster, c.ward_cluster, c.label_en, c.label_tr,
                   c.pc1, c.pc2, c.distance
            FROM clusters c JOIN cities ci USING (plate) WHERE c.run_id = :run ORDER BY c.plate
            """
        ),
        {"run": run["id"]},
    )
    profiles = fetch_all(
        db,
        text(
            """
            SELECT c.cluster, i.indicator, avg(i.value) AS mean,
                   avg(avg(i.value)) OVER (PARTITION BY i.indicator) AS national_mean
            FROM clusters c JOIN city_indicators i USING (plate)
            WHERE c.run_id = :run GROUP BY c.cluster, i.indicator ORDER BY i.indicator, c.cluster
            """
        ),
        {"run": run["id"]},
    )
    return {"trained_on": run["trained_on"], "members": members, "profiles": profiles}


class ComparedIndicator(BaseModel):
    plate: int
    indicator: str
    value: float | None
    year: int
    source: str


def _plates(value: str) -> list[int]:
    try:
        plates = sorted({int(part) for part in value.split(",")})
    except ValueError:
        raise HTTPException(422, "plates must be comma-separated province codes") from None
    if not 2 <= len(plates) <= 6 or not all(1 <= plate <= 81 for plate in plates):
        raise HTTPException(422, "give two to six province codes between 1 and 81")
    return plates


@router.get("/compare", response_model=list[ComparedIndicator])
def compare(
    db: Db,
    plates: Annotated[str, Query(description="Two to six plate codes, e.g. 34,6,35")],
) -> list[dict[str, Any]]:
    """Every indicator for two to six provinces, side by side."""
    return fetch_all(
        db,
        text(
            """
            SELECT plate, indicator, value, year, source FROM city_indicators
            WHERE plate = ANY(:plates) ORDER BY indicator, plate
            """
        ),
        {"plates": _plates(plates)},
    )


class TrafficCity(BaseModel):
    plate: int
    name: str
    congestion_pct: float | None
    travel_time_10km_s: float | None
    rush_hour_speed_kmh: float | None
    distance_15min_km: float | None
    source_url: str | None


@router.get("/traffic/summary", response_model=list[TrafficCity], tags=["series"])
def traffic_summary(db: Db) -> list[dict[str, Any]]:
    """TomTom Traffic Index 2025 for the Turkish cities it covers."""
    return fetch_all(
        db,
        text(
            """
            SELECT t.plate, c.name, t.congestion_pct, t.travel_time_10km_s,
                   t.rush_hour_speed_kmh, t.distance_15min_km, t.source_url
            FROM traffic_summary t JOIN cities c USING (plate) ORDER BY t.congestion_pct DESC
            """
        ),
    )


class ModelRun(BaseModel):
    task: str
    trained_on: date
    summary: list[dict[str, Any]]
    card: str


@router.get("/models/{task}", response_model=ModelRun)
def model_card(task: Literal["clustering", "anomaly", "forecasting"], db: Db) -> dict[str, Any]:
    """The latest model card (Markdown) and its metrics table."""
    row = fetch_one(
        db,
        text(
            "SELECT task, trained_on, summary, card FROM model_runs"
            " WHERE task = :task ORDER BY id DESC LIMIT 1"
        ),
        {"task": task},
    )
    if row is None:
        raise HTTPException(404, "this model has not been loaded")
    return row
