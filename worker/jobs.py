"""The worker's jobs: refresh recent data, issue live forecasts and scan new
days for unusual air.

``refresh`` runs every morning. It fetches the last two weeks of CAMS air
quality and the Open-Meteo weather (past and next week) for the 81 provincial
capitals, stores the completed days, and forecasts the next seven days from
yesterday. ``scan`` scores each new day against the DBSCAN model fitted by
``python -m ml.anomaly``: from the last week of station readings in the pilot
cities, and from the stored CAMS days elsewhere. ``report`` then writes the
day's smart city report for each province in both languages, so the reports'
history is kept.

Both read the newest model files from ``models/``; the Compose file mounts
that folder into the container.
"""

import json
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import joblib
import numpy as np
import pandas as pd
from sqlalchemy import Connection, Table, delete, select, text
from sqlalchemy.dialects.postgresql import insert

from api import tables as t
from api.load import records
from api.reports import builder
from ml.anomaly.model import POLLUTANTS as ANOMALY_POLLUTANTS
from ml.anomaly.model import describe, score_days
from ml.forecasting.dataset import HORIZONS, TARGETS, design
from pipeline import fetch_air_quality, fetch_weather, http
from pipeline import preprocess_stations as stations_prep
from pipeline.build_features import build
from pipeline.clean import POLLUTANTS, clean_hourly
from pipeline.config import MODELS
from pipeline.fetch_stations import Portal, fetch_window
from pipeline.open_meteo import hourly_frame
from pipeline.preprocess import (
    INDICES,
    WEATHER,
    WEATHER_NONNEGATIVE,
    daily_air_quality,
    daily_weather,
)

log = logging.getLogger("citypulse.worker")

LOCAL = ZoneInfo("Europe/Istanbul")
AIR_URL = fetch_air_quality.URL
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
# Lags reach back seven days and the 7-day mean another six.
PAST_DAYS = 14
SCAN_DAYS = 7


def today_local() -> date:
    return datetime.now(LOCAL).date()


def newest(task: str) -> Path:
    files = sorted((MODELS / task).glob("*.joblib"))
    if not files:
        raise FileNotFoundError(f"no {task} model in {MODELS / task}; run make models")
    return files[-1]


def centres(connection: Connection) -> pd.DataFrame:
    rows = connection.execute(
        text("SELECT plate, ST_Y(centre) AS lat, ST_X(centre) AS lon FROM cities ORDER BY plate")
    ).mappings()
    return pd.DataFrame([dict(row) for row in rows])


def fetch_recent(
    url: str, centres: pd.DataFrame, variables: tuple[str, ...], forecast_days: int
) -> pd.DataFrame:
    pieces = []
    for plate, lat, lon in centres[["plate", "lat", "lon"]].itertuples(index=False):
        payload = http.get_json(
            url,
            params={
                "latitude": lat,
                "longitude": lon,
                "hourly": ",".join(variables),
                "past_days": PAST_DAYS,
                "forecast_days": forecast_days,
                "timezone": "GMT",
            },
            use_cache=False,
            pause=0.3,
        )
        frame = hourly_frame(payload, variables)
        frame.insert(0, "plate", int(plate))
        pieces.append(frame)
    return pd.concat(pieces, ignore_index=True)


def recent_data(centres: pd.DataFrame, today: date) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Cleaned hourly air quality up to the start of today, and one daily table
    with air quality up to yesterday and weather up to a week ahead."""
    midnight = pd.Timestamp(today, tz=LOCAL).tz_convert("UTC")
    air = fetch_recent(AIR_URL, centres, fetch_air_quality.POLLUTANTS, forecast_days=1)
    # Hours from today on are CAMS forecasts, not analyses: leave them out.
    air = drop_outages(air[air["time"] < midnight])
    air, _ = clean_hourly(air, [*POLLUTANTS, *INDICES])
    weather = fetch_recent(WEATHER_URL, centres, fetch_weather.VARIABLES, forecast_days=8)
    weather, _ = clean_hourly(weather, WEATHER, nonnegative=WEATHER_NONNEGATIVE)
    daily = daily_air_quality(air).join(daily_weather(weather), how="outer").reset_index()
    return air, daily


def drop_outages(air: pd.DataFrame) -> pd.DataFrame:
    """Drop hours in which every pollutant is exactly zero. CAMS never gives
    clean air of zero; the API returns such hours when the analysis for a day
    is missing, and their means would read as a spotless day."""
    outage = (air[list(POLLUTANTS)].fillna(0) == 0).all(axis=1)
    if outage.any():
        log.warning("refresh: dropped %d hours with every pollutant at zero", int(outage.sum()))
    return air[~outage]


def latest_origin(daily: pd.DataFrame, today: date) -> date:
    """Yesterday, or the last earlier day with air quality if yesterday's
    analysis is not out yet, so the live forecast does not go blank."""
    yesterday = today - timedelta(days=1)
    observed = daily.loc[daily["pm2_5"].notna(), "date"]
    observed = observed[observed <= pd.Timestamp(yesterday)]
    return yesterday if observed.empty else min(yesterday, observed.max().date())


def upsert(connection: Connection, table: Table, frame: pd.DataFrame) -> int:
    rows = list(records(frame))
    if not rows:
        return 0
    statement = insert(table)
    keys = {column.name for column in table.primary_key.columns}
    statement = statement.on_conflict_do_update(
        index_elements=list(keys),
        set_={c: statement.excluded[c] for c in frame.columns if c not in keys},
    )
    connection.execute(statement, rows)
    return len(rows)


def store_observed(
    connection: Connection, air: pd.DataFrame, daily: pd.DataFrame, origin: date
) -> None:
    hourly_columns = [c.name for c in t.air_quality_hourly.columns]
    upsert(connection, t.air_quality_hourly, air[hourly_columns])

    observed = daily[daily["date"] <= pd.Timestamp(origin)].copy()
    observed["date"] = observed["date"].dt.date
    air_columns = ["plate", "date", *POLLUTANTS, "dust", "european_aqi"]
    upsert(
        connection,
        t.air_quality_daily,
        observed.dropna(subset=["pm2_5"])[air_columns].assign(source="model"),
    )
    weather = observed.rename(columns={"wind_direction_mean": "wind_direction"})
    upsert(connection, t.weather_daily, weather[[c.name for c in t.weather_daily.columns]])
    log.info("refresh: stored %d hourly rows and days up to %s", len(air), origin)


def forecast_rows(daily: pd.DataFrame, bundle: dict[str, Any], origin: date) -> pd.DataFrame:
    features = build(daily)
    pieces = []
    for target in TARGETS:
        for horizon in HORIZONS:
            entry = bundle[f"{target}_h{horizon}"]
            rows = design(features, target, horizon)
            today = rows.take(
                (rows.meta["origin_date"] == pd.Timestamp(origin))
                & rows.meta["persistence"].notna()
            )
            if today.x.empty:
                continue
            x = entry["imputer"].transform(today.x, today.meta)
            x = x.reindex(columns=entry["columns"], fill_value=0.0)
            value = np.clip(entry["random_forest"].predict(x), 0, None)
            low, high = entry["interval"]
            pieces.append(
                pd.DataFrame(
                    {
                        "plate": today.meta["plate"].to_numpy(),
                        "target": target,
                        "origin_date": origin,
                        "horizon": horizon,
                        "model": "random_forest",
                        "target_date": (today.meta["target_date"]).dt.date.to_numpy(),
                        "value": value,
                        "low": np.clip(value + low, 0, None),
                        "high": value + high,
                        "kind": "live",
                    }
                )
            )
    return pd.concat(pieces, ignore_index=True) if pieces else pd.DataFrame()


def refresh(connection: Connection, today: date | None = None) -> int:
    today = today or today_local()
    air, daily = recent_data(centres(connection), today)
    origin = latest_origin(daily, today)
    store_observed(connection, air, daily, origin)

    bundle = joblib.load(newest("forecasting"))
    rows = forecast_rows(daily, bundle, origin)
    connection.execute(
        delete(t.forecasts).where(t.forecasts.c.kind == "live", t.forecasts.c.origin_date == origin)
    )
    upsert(connection, t.forecasts, rows)
    log.info("refresh: %d live forecasts from %s", len(rows), origin)
    return len(rows)


def station_days(keep: pd.DataFrame, plate: int, start: date, stop: date) -> pd.DataFrame:
    """City daily means from the stations, using only the station and
    pollutant pairs the model was trained on (``keep``, indexed by station)."""
    station_ids = [str(sid) for sid in keep.index[keep.any(axis=1)]]
    portal = Portal()
    frames = [fetch_window(portal, sid, start, stop) for sid in station_ids]
    frames = [f for f in frames if not f.empty]
    if not frames:
        return pd.DataFrame()
    readings = pd.concat(frames, ignore_index=True)
    hourly, _ = clean_hourly(
        readings[["time", "station_id", *stations_prep.POLLUTANTS]],
        stations_prep.POLLUTANTS,
        key="station_id",
        stuck=True,
    )
    stations = pd.DataFrame({"station_id": station_ids, "plate": plate})
    by_year = pd.concat(
        {year: keep.loc[station_ids] for year in sorted({start.year, stop.year})},
        names=["year", "station_id"],
    ).swaplevel()
    return stations_prep.city_daily(hourly, stations, by_year)


def model_days(connection: Connection, plate: int, start: date, stop: date) -> pd.DataFrame:
    """Stored daily CAMS means, for provinces without a station model."""
    columns = [t.air_quality_daily.c[name] for name in ANOMALY_POLLUTANTS]
    query = select(t.air_quality_daily.c.date, *columns).where(
        t.air_quality_daily.c.plate == plate,
        t.air_quality_daily.c.source == "model",
        t.air_quality_daily.c.date.between(start, stop),
    )
    frame = pd.DataFrame([dict(r) for r in connection.execute(query).mappings()])
    if frame.empty:
        return frame
    return frame.assign(date=pd.to_datetime(frame["date"]))


def context(connection: Connection, plate: int, start: date, stop: date) -> pd.DataFrame:
    query = (
        select(
            t.air_quality_daily.c.date,
            t.air_quality_daily.c.dust,
            t.weather_daily.c.wind_speed_mean,
            t.weather_daily.c.blh_mean,
        )
        .join(
            t.weather_daily,
            (t.weather_daily.c.plate == t.air_quality_daily.c.plate)
            & (t.weather_daily.c.date == t.air_quality_daily.c.date),
        )
        .where(
            t.air_quality_daily.c.plate == plate,
            t.air_quality_daily.c.source == "model",
            t.air_quality_daily.c.date.between(start, stop),
        )
    )
    frame = pd.DataFrame([dict(r) for r in connection.execute(query).mappings()])
    if frame.empty:
        return frame
    return frame.assign(date=pd.to_datetime(frame["date"])).set_index("date")


def scan(connection: Connection, today: date | None = None) -> int:
    today = today or today_local()
    start = today - timedelta(days=SCAN_DAYS)
    bundle = joblib.load(newest("anomaly"))
    found = 0
    for plate, entry in bundle.items():
        try:
            if entry.get("source", "station") == "model":
                days = model_days(connection, plate, start, today)
            else:
                days = station_days(entry["keep"], plate, start, today)
        except (RuntimeError, OSError) as error:
            log.warning("scan: no new days for %02d: %s", plate, error)
            continue
        if days.empty:
            continue
        scored = score_days(entry["model"], days.set_index("date"))
        unusual = scored[scored["unusual"]]
        weather = context(connection, plate, start, today)
        rows = pd.DataFrame(
            {
                "plate": plate,
                "date": [day.date() for day in unusual.index],
                "method": "dbscan",
                "score": unusual["score"].to_numpy(),
                "cause": [
                    describe(weather.loc[day], day.month, entry["thresholds"])
                    if day in weather.index
                    else "unknown"
                    for day in unusual.index
                ],
            }
        )
        found += upsert(connection, t.anomalies, rows)
        log.info("scan: %02d, %d days scored, %d unusual", plate, len(scored), len(unusual))
    return found


def report(connection: Connection, today: date | None = None) -> int:
    """Store today's report of every province in Turkish and English."""
    today = today or today_local()
    plates = connection.execute(text("SELECT plate FROM cities ORDER BY plate")).scalars().all()
    rows = [
        {"plate": plate, "lang": lang, "body": builder.build(connection, plate, lang, today)}
        for plate in plates
        for lang in builder.LANGS
    ]
    statement = insert(t.city_reports)
    statement = statement.on_conflict_do_update(
        index_elements=["plate", "lang"],
        set_={"body": statement.excluded.body, "created_at": text("now()")},
    )
    # JSON cannot hold dates; the stored body uses ISO strings like the API.
    connection.execute(
        statement,
        [{**row, "body": json.loads(json.dumps(row["body"], default=str))} for row in rows],
    )
    log.info("report: %d reports stored", len(rows))
    return len(rows)
