"""Liveability profile: five dimension scores and an overall score per province.

Each indicator is min-max scaled to 0-100 across the provinces that have it,
flipped where lower is better. Across the 81 provinces values are first clipped
to their 5th and 95th percentiles, so one outlier (Istanbul's stop density, a
small province's museums per person) cannot squash everyone else into a narrow
band. Most indicators exist for all 81 provinces;
traffic (TomTom) and the near-future trend exist only for the six pilots, so
those are scaled among the pilots and the report says so. A dimension score is
the mean of its available indicators, and the overall score is the weighted
mean of the available dimensions (equal weights by default).

``score`` is pure and works on a plain DataFrame; ``load_inputs`` builds that
frame from the database.
"""

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
from sqlalchemy import Connection, text

Direction = Literal[1, -1]


@dataclass(frozen=True)
class Spec:
    indicator: str
    direction: Direction
    pilot_only: bool = False


DIMENSIONS: dict[str, tuple[Spec, ...]] = {
    "amenities": (
        Spec("hospital_per_100k", 1),
        Spec("university_per_100k", 1),
        Spec("school_per_100k", 1),
        # TÜİK Provincial Life Index 2015 sub-indices: used if they are loaded into
        # city_indicators. No loader writes them yet (the files are not downloaded).
        Spec("life_index_health", 1),
        Spec("life_index_education", 1),
    ),
    "transport": (
        Spec("congestion_pct", -1, pilot_only=True),
        Spec("travel_time_10km_s", -1, pilot_only=True),
        Spec("transit_stops_per_km2", 1),
    ),
    "environment": (
        Spec("pm2_5_mean", -1),
        Spec("good_aqi_day_share", 1),
        Spec("green_m2_per_person", 1),
    ),
    "social": (
        Spec("museum_per_100k", 1),
        Spec("theatre_per_100k", 1),
        Spec("restaurant_per_100k", 1),
        Spec("cafe_per_100k", 1),
        Spec("park_per_100k", 1),
    ),
    "trend": (
        Spec("forecast_change_pct", -1, pilot_only=True),
        Spec("anomaly_days_90d", -1, pilot_only=True),
    ),
}

SPECS: dict[str, Spec] = {s.indicator: s for specs in DIMENSIONS.values() for s in specs}


@dataclass(frozen=True)
class Profile:
    indicators: pd.DataFrame  # plate x indicator, 0-100 (higher is better)
    dimensions: pd.DataFrame  # plate x dimension, 0-100
    overall: pd.Series  # plate -> 0-100
    percentiles: pd.DataFrame  # plate x dimension (+ "overall"): % of peers scored lower
    indicator_percentiles: pd.DataFrame  # plate x indicator: % of peers placed lower


CLIP = (0.05, 0.95)


def scale(values: pd.Series, direction: Direction, clip: bool = False) -> pd.Series:
    """Min-max to 0-100, flipped when lower is better. A constant column is 50."""
    if clip:
        values = values.clip(float(values.quantile(CLIP[0])), float(values.quantile(CLIP[1])))
    low, high = values.min(), values.max()
    if pd.isna(low) or high == low:
        return values.where(values.isna(), 50.0)
    scaled: pd.Series = (values - low) / (high - low) * 100
    return scaled if direction == 1 else 100 - scaled


def better_than(values: pd.Series) -> pd.Series:
    """Share (0-100) of the other provinces with a value strictly lower."""
    present = values.dropna()
    n = len(present)
    if n <= 1:
        return values.where(values.isna(), 100.0)
    lower = present.apply(lambda v: float((present < v).sum()))
    return (lower / (n - 1) * 100).reindex(values.index)


def score(raw: pd.DataFrame, pilots: list[int], weights: dict[str, float] | None = None) -> Profile:
    """Scores for every row of ``raw`` (index: plate, columns: indicators)."""
    weights = weights or {d: 1.0 for d in DIMENSIONS}
    scaled = pd.DataFrame(index=raw.index)
    for name, spec in SPECS.items():
        if name not in raw or raw[name].isna().all():
            continue
        column = raw[name].astype(float)
        if spec.pilot_only:
            column = column.where(column.index.isin(pilots))
        scaled[name] = scale(column, spec.direction, clip=not spec.pilot_only)

    dimensions = pd.DataFrame(index=raw.index)
    for dimension, specs in DIMENSIONS.items():
        columns = [s.indicator for s in specs if s.indicator in scaled]
        if columns:
            dimensions[dimension] = scaled[columns].mean(axis=1, skipna=True)

    w = pd.Series({d: weights.get(d, 0.0) for d in dimensions.columns}, dtype=float)
    present = dimensions.notna()
    total = (dimensions.fillna(0) * w).sum(axis=1)
    weight_sum = (present * w).sum(axis=1).replace(0, np.nan)
    overall = total / weight_sum

    percentiles = pd.DataFrame({d: better_than(dimensions[d]) for d in dimensions.columns})
    percentiles["overall"] = better_than(overall)
    # Ranks use the unclipped values, so the top province stays on top.
    ranks = pd.DataFrame(
        {
            name: better_than(
                raw[name].astype(float).where(scaled[name].notna()) * SPECS[name].direction
            )
            for name in scaled.columns
        }
    )
    return Profile(scaled, dimensions, overall, percentiles, ranks)


INDICATOR_QUERY = text(
    """
    SELECT DISTINCT ON (plate, indicator) plate, indicator, value, year, source
    FROM city_indicators ORDER BY plate, indicator, year DESC
    """
)

TRAFFIC_QUERY = text("SELECT plate, congestion_pct, travel_time_10km_s FROM traffic_summary")

# Mean of the newest live (or last backtest) 7-day PM2.5 forecast against the
# mean of the 30 days before its origin, as a percentage change.
FORECAST_CHANGE_QUERY = text(
    """
    WITH latest AS (
        SELECT DISTINCT ON (plate) plate, kind, origin_date FROM forecasts
        WHERE target = 'pm2_5' AND model = 'random_forest' AND (kind = 'live' OR horizon = 7)
        ORDER BY plate, kind = 'live' DESC, origin_date DESC
    ), ahead AS (
        SELECT l.plate, l.origin_date, avg(f.value) AS mean_ahead
        FROM latest l JOIN forecasts f
          ON f.plate = l.plate AND f.kind = l.kind AND f.origin_date = l.origin_date
         AND f.target = 'pm2_5' AND f.model = 'random_forest'
        GROUP BY l.plate, l.origin_date
    )
    SELECT a.plate, a.origin_date, a.mean_ahead, avg(d.pm2_5) AS mean_past
    FROM ahead a JOIN air_quality_daily d
      ON d.plate = a.plate AND d.source = 'model'
     AND d.date BETWEEN a.origin_date - 29 AND a.origin_date
    GROUP BY a.plate, a.origin_date, a.mean_ahead
    """
)

ANOMALY_QUERY = text(
    """
    SELECT plate, count(DISTINCT date) AS days FROM anomalies
    WHERE method = 'dbscan' AND date > CAST(:today AS date) - 90
    GROUP BY plate
    """
)


def load_inputs(
    conn: Connection, today: pd.Timestamp, pilots: list[int]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Raw indicator values (plate x indicator) and their source and year."""
    rows = pd.DataFrame(conn.execute(INDICATOR_QUERY).mappings().all())
    raw = rows.pivot_table(index="plate", columns="indicator", values="value", aggfunc="first")
    raw = raw.astype(float)
    meta = rows[["indicator", "year", "source"]].drop_duplicates("indicator").set_index("indicator")

    traffic = pd.DataFrame(conn.execute(TRAFFIC_QUERY).mappings().all())
    if not traffic.empty:
        raw = raw.join(traffic.set_index("plate").astype(float), how="left")
        meta.loc["congestion_pct"] = (2025, "TomTom Traffic Index")
        meta.loc["travel_time_10km_s"] = (2025, "TomTom Traffic Index")

    change = pd.DataFrame(conn.execute(FORECAST_CHANGE_QUERY).mappings().all())
    if not change.empty:
        change = change.set_index("plate")
        pct = (change["mean_ahead"].astype(float) / change["mean_past"].astype(float) - 1) * 100
        raw["forecast_change_pct"] = pct
        meta.loc["forecast_change_pct"] = (today.year, "CityPulse forecast")

    anomalies = pd.DataFrame(conn.execute(ANOMALY_QUERY, {"today": today.date()}).mappings().all())
    # The scan covers the pilots only; a pilot without a flagged day scores 0.
    raw["anomaly_days_90d"] = np.nan
    raw.loc[raw.index.isin(pilots), "anomaly_days_90d"] = 0.0
    if not anomalies.empty:
        counts = anomalies.set_index("plate")["days"].astype(float)
        raw.loc[counts.index, "anomaly_days_90d"] = counts
    meta.loc["anomaly_days_90d"] = (today.year, "CityPulse anomaly scan")
    return raw, meta
