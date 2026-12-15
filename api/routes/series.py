"""Time series per province: air quality, weather and unusual days for all 81;
station measurements and traffic for the pilot cities only."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text

from api.db import Db, fetch_all
from api.params import (
    EndDate,
    Plate,
    Source,
    StartDate,
    date_range,
    hourly_range,
    pilot,
)

router = APIRouter(prefix="/api/cities/{plate}", tags=["series"])
LOCAL = ZoneInfo("Europe/Istanbul")
TRAFFIC_LAST_DAY = date(2025, 1, 31)


class AirQualityDay(BaseModel):
    date: date
    pm10: float | None
    pm2_5: float | None
    nitrogen_dioxide: float | None
    ozone: float | None
    sulphur_dioxide: float | None
    carbon_monoxide: float | None
    dust: float | None
    european_aqi: float | None


class AirQualityHour(BaseModel):
    time: datetime
    pm10: float | None
    pm2_5: float | None
    nitrogen_dioxide: float | None
    ozone: float | None
    sulphur_dioxide: float | None
    carbon_monoxide: float | None
    dust: float | None
    european_aqi: float | None


@router.get("/air-quality", response_model=list[AirQualityDay])
def air_quality(
    plate: Plate,
    db: Db,
    start: StartDate = None,
    end: EndDate = None,
    source: Source = "model",
) -> list[dict[str, Any]]:
    """Daily means. ``model`` is CAMS through Open-Meteo, complete and gap-free;
    ``station`` is the mean of the city's monitoring stations, with no dust or
    AQI and with gaps where stations were down; it exists for the pilot cities
    only."""
    if source == "station":
        pilot(plate)
    period = date_range(start, end)
    return fetch_all(
        db,
        text(
            """
            SELECT date, pm10, pm2_5, nitrogen_dioxide, ozone, sulphur_dioxide, carbon_monoxide,
                   dust, european_aqi
            FROM air_quality_daily
            WHERE plate = :plate AND source = :source AND date BETWEEN :start AND :end
            ORDER BY date
            """
        ),
        {"plate": plate, "source": source, "start": period.start, "end": period.end},
    )


def _utc_bounds(start: date, end: date) -> tuple[datetime, datetime]:
    """Local Istanbul days to a half-open UTC interval."""
    first = datetime.combine(start, time(), LOCAL).astimezone(UTC)
    last = datetime.combine(end + timedelta(days=1), time(), LOCAL).astimezone(UTC)
    return first, last


@router.get("/air-quality/hourly", response_model=list[AirQualityHour])
def air_quality_hourly(
    plate: Plate, db: Db, start: StartDate = None, end: EndDate = None
) -> list[dict[str, Any]]:
    """Hourly CAMS values, at most 31 days per request. Times are UTC."""
    period = hourly_range(start, end)
    first, last = _utc_bounds(period.start, period.end)
    return fetch_all(
        db,
        text(
            """
            SELECT time, pm10, pm2_5, nitrogen_dioxide, ozone, sulphur_dioxide, carbon_monoxide,
                   dust, european_aqi
            FROM air_quality_hourly
            WHERE plate = :plate AND time >= :first AND time < :last ORDER BY time
            """
        ),
        {"plate": plate, "first": first, "last": last},
    )


class WeatherDay(BaseModel):
    date: date
    temperature_mean: float | None
    temperature_min: float | None
    temperature_max: float | None
    humidity_mean: float | None
    precipitation_sum: float | None
    wind_speed_mean: float | None
    wind_direction: float | None
    pressure_mean: float | None
    blh_mean: float | None


@router.get("/weather", response_model=list[WeatherDay])
def weather(
    plate: Plate, db: Db, start: StartDate = None, end: EndDate = None
) -> list[dict[str, Any]]:
    """Daily ERA5 weather. Wind direction is where the wind blows from, in
    degrees; ``blh_mean`` is the boundary layer height in metres."""
    period = date_range(start, end)
    return fetch_all(
        db,
        text(
            """
            SELECT date, temperature_mean, temperature_min, temperature_max, humidity_mean,
                   precipitation_sum, wind_speed_mean, wind_direction, pressure_mean, blh_mean
            FROM weather_daily
            WHERE plate = :plate AND date BETWEEN :start AND :end ORDER BY date
            """
        ),
        {"plate": plate, "start": period.start, "end": period.end},
    )


class Anomaly(BaseModel):
    date: date
    method: str
    score: float | None
    cause: str | None


AnomalyMethod = Literal["dbscan", "isolation_forest", "lof", "iqr", "zscore"]


@router.get("/anomalies", response_model=list[Anomaly])
def anomalies(
    plate: Plate,
    db: Db,
    method: Annotated[list[AnomalyMethod] | None, Query()] = None,
    start: StartDate = None,
    end: EndDate = None,
) -> list[dict[str, Any]]:
    """Unusual air quality days. Without ``method`` every method is returned;
    the cause is filled for DBSCAN days. Defaults to the whole study period."""
    period = date_range(start or date(2023, 1, 1), end)
    return fetch_all(
        db,
        text(
            """
            SELECT date, method, score, cause FROM anomalies
            WHERE plate = :plate AND date BETWEEN :start AND :end
              AND (CAST(:methods AS text[]) IS NULL OR method = ANY(:methods))
            ORDER BY date, method
            """
        ),
        {
            "plate": plate,
            "start": period.start,
            "end": period.end,
            "methods": list(method) if method else None,
        },
    )


class TrafficHour(BaseModel):
    time: datetime
    avg_speed_kmh: float | None
    vehicles: float | None


class TrafficProfile(BaseModel):
    day_type: str
    hour: int
    avg_speed_kmh: float | None
    vehicles: float | None


def _traffic_city(plate: int) -> None:
    pilot(plate)
    if plate != 34:
        raise HTTPException(404, "hourly traffic is only published for İstanbul")


@router.get("/traffic", response_model=list[TrafficHour])
def traffic(
    plate: Plate, db: Db, start: StartDate = None, end: EndDate = None
) -> list[dict[str, Any]]:
    """İstanbul's city-wide hourly mean speed and vehicle count (İBB), at
    most 31 days per request. The series covers 2023-01 to 2025-01."""
    _traffic_city(plate)
    period = hourly_range(start, end, TRAFFIC_LAST_DAY)
    first, last = _utc_bounds(period.start, period.end)
    return fetch_all(
        db,
        text(
            """
            SELECT time, avg_speed_kmh, vehicles FROM traffic_hourly
            WHERE plate = :plate AND time >= :first AND time < :last ORDER BY time
            """
        ),
        {"plate": plate, "first": first, "last": last},
    )


@router.get("/traffic/profile", response_model=list[TrafficProfile])
def traffic_profile(plate: Plate, db: Db) -> list[dict[str, Any]]:
    """Mean speed and vehicles by local hour, for weekdays and weekends."""
    _traffic_city(plate)
    return fetch_all(
        db,
        text(
            """
            SELECT CASE WHEN extract(isodow FROM local) >= 6 THEN 'weekend' ELSE 'weekday' END
                       AS day_type,
                   extract(hour FROM local)::int AS hour,
                   avg(avg_speed_kmh) AS avg_speed_kmh, avg(vehicles) AS vehicles
            FROM (SELECT time AT TIME ZONE 'Europe/Istanbul' AS local, avg_speed_kmh, vehicles
                  FROM traffic_hourly WHERE plate = :plate) t
            GROUP BY 1, 2 ORDER BY 1, 2
            """
        ),
        {"plate": plate},
    )
