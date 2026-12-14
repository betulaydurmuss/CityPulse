"""Load processed data and model outputs into PostGIS: ``python -m api.load``.

Every table is emptied and refilled in one transaction, so the API never sees a
half-loaded database. Run ``alembic upgrade head`` first. Inputs are the files
written by ``python -m pipeline`` and ``make models``.
"""

import argparse
import json
import logging
import math
import re
from collections.abc import Iterable, Iterator
from datetime import date
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry
from sqlalchemy import Connection, Table, create_engine, insert, text

from api import tables as t
from api.settings import get_settings
from pipeline.config import (
    CROSS_SECTION_YEAR,
    INTERIM,
    MANUAL,
    PILOT_PLATES,
    PROCESSED,
    RAW,
    REPORTS,
)

log = logging.getLogger(__name__)

BATCH = 5_000
EQUAL_AREA_CRS = "EPSG:6933"
FORECAST_METHODS = ("persistence", "seasonal_naive", "linear", "ridge", "random_forest")
OSM_YEAR = 2026
LIFE_INDEX = MANUAL / "tuik" / "life_index_2015.csv"
LIFE_INDEX_YEAR = 2015
INDICATOR_SOURCES = (
    (re.compile(r"_mean$|^good_aqi_day_share$"), "CAMS", CROSS_SECTION_YEAR),
    (re.compile(r"^population$|^density$"), "TÜİK", CROSS_SECTION_YEAR),
    (re.compile(r"^area_km2$"), "geoBoundaries", CROSS_SECTION_YEAR),
    (re.compile(r"_per_100k$|_per_km2$|_per_person$"), "OpenStreetMap", OSM_YEAR),
)


def _clean(value: Any) -> Any:
    """NaN and numpy scalars to plain Python values the driver accepts."""
    if value is None or value is pd.NaT:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, np.generic):
        return _clean(value.item())
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    return value


def records(frame: pd.DataFrame) -> Iterator[dict[str, Any]]:
    columns = list(frame.columns)
    for row in frame.itertuples(index=False, name=None):
        yield {column: _clean(value) for column, value in zip(columns, row, strict=True)}


def write(connection: Connection, table: Table, rows: Iterable[dict[str, Any]]) -> int:
    count, batch = 0, []
    for row in rows:
        batch.append(row)
        if len(batch) == BATCH:
            connection.execute(insert(table), batch)
            count, batch = count + len(batch), []
    if batch:
        connection.execute(insert(table), batch)
        count += len(batch)
    log.info("load: %s, %d rows", table.name, count)
    return count


def ewkt(geometry: BaseGeometry | None, multi: bool = False) -> str | None:
    if geometry is None or geometry.is_empty:
        return None
    if multi and isinstance(geometry, Polygon):
        geometry = MultiPolygon([geometry])
    return f"SRID=4326;{geometry.wkt}"


def city_rows() -> pd.DataFrame:
    shapes = gpd.read_file(RAW / "geo" / "provinces.geojson")
    provinces = pd.read_parquet(PROCESSED / "provinces.parquet")[["plate", "population", "density"]]
    frame = shapes.merge(provinces, on="plate", how="left")
    return pd.DataFrame(
        {
            "plate": frame["plate"],
            "name": frame["name"],
            "nuts1": frame["nuts1"],
            "is_pilot": frame["plate"].isin(PILOT_PLATES),
            "population": frame["population"],
            "population_year": CROSS_SECTION_YEAR,
            "area_km2": frame["area_km2"],
            "density": frame["density"],
            "centre": [
                f"SRID=4326;POINT({lon} {lat})"
                for lon, lat in zip(frame["centre_lon"], frame["centre_lat"], strict=True)
            ],
            "geom": [ewkt(g, multi=True) for g in frame.geometry],
        }
    )


def text_rows() -> pd.DataFrame:
    summaries = json.loads((RAW / "wikipedia" / "summaries.json").read_text(encoding="utf-8"))
    rows = [
        {"plate": entry["plate"], "lang": lang}
        | {key: entry[lang][key] for key in ("title", "extract", "url", "licence")}
        for entry in summaries.values()
        for lang in ("tr", "en")
        if lang in entry
    ]
    return pd.DataFrame(rows)


def district_rows() -> pd.DataFrame:
    frame = gpd.read_file(RAW / "geo" / "districts.geojson")
    return pd.DataFrame(
        {
            "plate": frame["plate"],
            "name": frame["district"],
            "area_km2": frame["area_km2"],
            "geom": [ewkt(g, multi=True) for g in frame.geometry],
        }
    )


def poi_rows() -> pd.DataFrame:
    frame = pd.read_parquet(RAW / "osm" / "pois.parquet")
    frame = frame[frame["plate"].isin(PILOT_PLATES)].copy()
    frame["geom"] = [
        f"SRID=4326;POINT({lon} {lat})" for lon, lat in zip(frame["lon"], frame["lat"], strict=True)
    ]
    return frame.drop(columns=["lat", "lon"])


def green_rows() -> pd.DataFrame:
    frame = gpd.read_parquet(RAW / "osm" / "green_areas.parquet")
    frame = frame[frame["plate"].isin(PILOT_PLATES)]
    return pd.DataFrame(
        {
            "osm_type": frame["osm_type"],
            "osm_id": frame["osm_id"],
            "plate": frame["plate"],
            "district": frame["district"],
            "kind": frame["kind"],
            "name": frame["name"],
            "area_m2": frame.geometry.to_crs(EQUAL_AREA_CRS).area,
            "geom": [ewkt(g, multi=True) for g in frame.geometry],
        }
    ).dropna(subset=["geom"])


def indicator_rows() -> pd.DataFrame:
    provinces = pd.read_parquet(PROCESSED / "provinces.parquet").drop(columns=["name", "nuts1"])
    long = provinces.melt(id_vars="plate", var_name="indicator", value_name="value")
    sources = []
    for indicator in long["indicator"]:
        match = next((s for s in INDICATOR_SOURCES if s[0].search(indicator)), None)
        if match is None:
            raise ValueError(f"no source recorded for indicator {indicator}")
        sources.append((match[1], match[2]))
    long["source"] = [s for s, _ in sources]
    long["year"] = [y for _, y in sources]
    return pd.concat([long, life_index_rows()], ignore_index=True)


def life_index_rows() -> pd.DataFrame:
    """TÜİK Provincial Life Index 2015: the 11 dimension indices (0-1) per province.

    The file is optional; without it the score leaves the sub-indices out and
    the report says so.
    """
    if not LIFE_INDEX.exists():
        log.warning("no %s; the Life Index is left out", LIFE_INDEX.name)
        return pd.DataFrame(columns=["plate", "indicator", "value", "source", "year"])
    frame = pd.read_csv(LIFE_INDEX).drop(columns=["name"])
    long = frame.melt(id_vars="plate", var_name="dimension", value_name="value")
    long["indicator"] = "life_index_" + long.pop("dimension")
    long["source"] = "TÜİK İllerde Yaşam Endeksi"
    long["year"] = LIFE_INDEX_YEAR
    return long[["plate", "indicator", "value", "source", "year"]]


def air_hourly_rows() -> pd.DataFrame:
    columns = ["plate", "time", *t.POLLUTANTS, "dust", "european_aqi"]
    return pd.read_parquet(INTERIM / "air_quality_hourly.parquet", columns=columns)


def air_daily_rows() -> pd.DataFrame:
    columns = ["plate", "date", *t.POLLUTANTS]
    model = pd.read_parquet(PROCESSED / "daily.parquet", columns=[*columns, "dust", "european_aqi"])
    station = pd.read_parquet(PROCESSED / "stations_daily.parquet", columns=columns)
    station = station.dropna(subset=list(t.POLLUTANTS), how="all")
    frame = pd.concat([model.assign(source="model"), station.assign(source="station")])
    frame["date"] = frame["date"].dt.date
    return frame


def weather_rows() -> pd.DataFrame:
    daily = pd.read_parquet(PROCESSED / "daily.parquet")
    # Meteorological convention: the direction the wind blows from.
    direction = np.degrees(np.arctan2(-daily["wind_u"], -daily["wind_v"])) % 360
    columns = [c.name for c in t.weather_daily.columns if c.name not in {"wind_direction"}]
    frame = daily.assign(wind_direction=direction)[[*columns, "wind_direction"]]
    frame["date"] = frame["date"].dt.date
    return frame


def traffic_rows() -> pd.DataFrame:
    parts = []
    for path in sorted((RAW / "ibb_traffic").glob("traffic_*.parquet")):
        frame = pd.read_parquet(path, columns=["time", "avg_speed", "vehicles"])
        parts.append(
            frame.groupby("time").agg(
                avg_speed_kmh=("avg_speed", "mean"),
                vehicles=("vehicles", "sum"),
                cells=("avg_speed", "size"),
            )
        )
    hourly = pd.concat(parts).groupby(level=0).sum(min_count=1).reset_index()
    hourly["time"] = pd.to_datetime(hourly["time"], utc=True)
    return hourly.assign(plate=34)


def traffic_summary_rows() -> pd.DataFrame:
    frame = pd.read_csv(MANUAL / "tomtom_2025.csv", parse_dates=["retrieved"])
    frame["retrieved"] = frame["retrieved"].dt.date
    return frame.drop(columns=["city"])


def _trained_on(card: str) -> date:
    found = re.search(r"Trained (\d{4}-\d{2}-\d{2})", card)
    return date.fromisoformat(found.group(1)) if found else date.today()


def model_run(connection: Connection, task: str, summary: pd.DataFrame) -> int:
    card = (REPORTS / f"model_card_{task}.md").read_text(encoding="utf-8")
    result = connection.execute(
        insert(t.model_runs).returning(t.model_runs.c.id),
        {
            "task": task,
            "trained_on": _trained_on(card),
            "summary": list(records(summary)),
            "card": card,
        },
    )
    run_id: int = result.scalar_one()
    return run_id


def forecast_rows() -> pd.DataFrame:
    test = pd.read_parquet(PROCESSED / "forecast_test.parquet")
    keys = ["plate", "target", "origin_date", "horizon", "target_date"]
    long = test.melt(
        id_vars=[*keys, "rf_low", "rf_high"],
        value_vars=list(FORECAST_METHODS),
        var_name="model",
        value_name="value",
    )
    forest = long["model"] == "random_forest"
    long["low"] = long["rf_low"].where(forest)
    long["high"] = long["rf_high"].where(forest)
    for column in ("origin_date", "target_date"):
        long[column] = long[column].dt.date
    return long.drop(columns=["rf_low", "rf_high"]).assign(kind="backtest")


def load(connection: Connection) -> None:
    names = ", ".join(table.name for table in reversed(t.metadata.sorted_tables))
    connection.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))

    write(connection, t.cities, records(city_rows()))
    write(connection, t.city_texts, records(text_rows()))
    write(connection, t.districts, records(district_rows()))
    write(connection, t.pois, records(poi_rows()))
    write(connection, t.green_areas, records(green_rows()))
    write(connection, t.city_indicators, records(indicator_rows()))
    write(connection, t.air_quality_hourly, records(air_hourly_rows()))
    write(connection, t.air_quality_daily, records(air_daily_rows()))
    write(connection, t.weather_daily, records(weather_rows()))
    write(connection, t.traffic_hourly, records(traffic_rows()))
    write(connection, t.traffic_summary, records(traffic_summary_rows()))

    run_id = model_run(connection, "clustering", pd.read_csv(REPORTS / "clustering_metrics.csv"))
    clusters = pd.read_parquet(PROCESSED / "clusters.parquet").drop(columns="name")
    clusters = clusters.rename(columns={"distance_to_centroid": "distance"})
    write(connection, t.clusters, records(clusters.assign(run_id=run_id)))
    similar = pd.read_parquet(PROCESSED / "similar_provinces.parquet")
    write(connection, t.similar_provinces, records(similar.assign(run_id=run_id)))

    model_run(connection, "anomaly", pd.read_csv(REPORTS / "anomaly_overlap.csv"))
    anomalies = pd.read_parquet(PROCESSED / "anomalies.parquet")
    anomalies["date"] = pd.to_datetime(anomalies["date"]).dt.date
    write(connection, t.anomalies, records(anomalies))

    model_run(connection, "forecasting", pd.read_csv(REPORTS / "forecast_metrics.csv"))
    write(connection, t.forecasts, records(forecast_rows()))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--if-empty",
        action="store_true",
        help="load only when the database has no cities yet (first start under Compose)",
    )
    args = parser.parse_args(argv)
    engine = create_engine(get_settings().database_url)
    with engine.begin() as connection:
        if args.if_empty and connection.execute(text("SELECT count(*) FROM cities")).scalar():
            log.info("database already loaded; nothing to do")
            return
        load(connection)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
