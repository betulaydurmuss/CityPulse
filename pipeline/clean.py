"""Cleaning rules for hourly series (KDD step 2: pre-processing).

Rules, in the order they are applied:
  1. duplicate (plate, time) rows are dropped;
  2. negative concentrations and physically impossible pairs (PM2.5 above
     PM10) are set to missing, because one of the two values must be wrong;
  3. gaps of at most three hours are filled by linear interpolation and
     flagged; longer gaps are left alone;
  4. outliers are flagged with IQR and z-score but never removed, because
     unusual days are what the anomaly module is looking for.

Every function returns its counts so the data quality report can show what
each rule changed.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

MAX_REPEAT_HOURS = 6
POLLUTANTS = ("pm10", "pm2_5", "nitrogen_dioxide", "ozone", "sulphur_dioxide", "carbon_monoxide")
MAX_GAP_HOURS = 3


@dataclass
class CleaningLog:
    rows_in: int = 0
    duplicates_dropped: int = 0
    negative_set_missing: int = 0
    impossible_pairs_set_missing: int = 0
    stuck_set_missing: dict[str, int] = field(default_factory=dict)
    missing_before_fill: dict[str, int] = field(default_factory=dict)
    filled: dict[str, int] = field(default_factory=dict)
    missing_after_fill: dict[str, int] = field(default_factory=dict)


def drop_duplicates(frame: pd.DataFrame, log: CleaningLog, key: str = "plate") -> pd.DataFrame:
    before = len(frame)
    frame = frame.drop_duplicates([key, "time"], keep="first")
    log.duplicates_dropped = before - len(frame)
    return frame


def mask_impossible(frame: pd.DataFrame, columns: Sequence[str], log: CleaningLog) -> pd.DataFrame:
    frame = frame.copy()
    present = [column for column in columns if column in frame]
    negative = frame[present] < 0
    log.negative_set_missing = int(negative.sum().sum())
    frame[present] = frame[present].mask(negative)

    if {"pm2_5", "pm10"} <= set(frame.columns):
        inverted = frame["pm2_5"] > frame["pm10"]
        log.impossible_pairs_set_missing = int(inverted.sum())
        frame.loc[inverted, ["pm2_5", "pm10"]] = np.nan
    return frame


def stuck_mask(series: pd.Series, max_repeat: int = MAX_REPEAT_HOURS) -> pd.Series:
    """True for every hour in a run of more than ``max_repeat`` identical
    readings: a sensor that repeats itself for that long has stopped measuring."""
    observed = series.notna()
    changed = series.ne(series.shift()) | ~observed
    run_id = changed.cumsum()
    run_length = series.groupby(run_id).transform("size")
    return observed & run_length.gt(max_repeat)


def mask_stuck(
    frame: pd.DataFrame, columns: Sequence[str], log: CleaningLog, key: str = "plate"
) -> pd.DataFrame:
    """Set stuck-sensor runs to missing, per series. Expects rows sorted by time."""
    frame = frame.sort_values([key, "time"]).copy()
    for column in columns:
        stuck = frame.groupby(key, sort=False)[column].transform(stuck_mask).astype(bool)
        log.stuck_set_missing[column] = int(stuck.sum())
        frame.loc[stuck, column] = np.nan
    return frame


def short_gap_mask(series: pd.Series, max_gap: int = MAX_GAP_HOURS) -> pd.Series:
    """True where a value is missing inside a run of at most ``max_gap`` gaps
    that has an observed value on both sides."""
    missing = series.isna()
    run_id = (missing != missing.shift()).cumsum()
    run_length = missing.groupby(run_id).transform("size")
    observed = series.notna()
    has_before = observed.cumsum().gt(0)
    has_after = observed[::-1].cumsum()[::-1].gt(0)
    return missing & run_length.le(max_gap) & has_before & has_after


def fill_short_gaps(
    frame: pd.DataFrame,
    columns: Sequence[str],
    log: CleaningLog,
    max_gap: int = MAX_GAP_HOURS,
    key: str = "plate",
) -> pd.DataFrame:
    """Interpolate short gaps per series (city or station) on a complete hourly index."""
    pieces = []
    for value, group in frame.groupby(key, sort=True):
        group = group.set_index("time").sort_index()
        full = pd.date_range(group.index.min(), group.index.max(), freq="h", tz="UTC")
        group = group.reindex(full)
        group[key] = value
        group["is_imputed"] = False
        for column in columns:
            fill = short_gap_mask(group[column], max_gap)
            interpolated = group[column].interpolate(method="time", limit_area="inside")
            group[column] = group[column].where(~fill, interpolated)
            group["is_imputed"] |= fill
            log.filled[column] = log.filled.get(column, 0) + int(fill.sum())
        pieces.append(group.rename_axis("time").reset_index())
    return pd.concat(pieces, ignore_index=True)


def iqr_flags(values: pd.Series, k: float = 1.5) -> pd.Series:
    q1, q3 = values.quantile([0.25, 0.75])
    spread = q3 - q1
    return (values < q1 - k * spread) | (values > q3 + k * spread)


def z_flags(values: pd.Series, threshold: float = 3.0) -> pd.Series:
    std = values.std()
    if not std:
        return pd.Series(False, index=values.index)
    return ((values - values.mean()) / std).abs() > threshold


def flag_outliers(frame: pd.DataFrame, columns: Sequence[str], by: str = "plate") -> pd.DataFrame:
    """Add ``<column>_iqr`` and ``<column>_z`` boolean flags, computed per city."""
    frame = frame.copy()
    for column in columns:
        grouped = frame.groupby(by)[column]
        frame[f"{column}_iqr"] = grouped.transform(iqr_flags).astype(bool)
        frame[f"{column}_z"] = grouped.transform(z_flags).astype(bool)
    return frame


def clean_hourly(
    frame: pd.DataFrame,
    columns: Sequence[str],
    nonnegative: Sequence[str] | None = None,
    key: str = "plate",
    stuck: bool = False,
) -> tuple[pd.DataFrame, CleaningLog]:
    """Apply rules 1-3 per series named by ``key``. ``nonnegative`` lists the
    columns that cannot fall below zero; it defaults to all of ``columns``
    (right for concentrations, wrong for temperature). ``stuck`` also blanks
    stuck-sensor runs, which only makes sense for measured data."""
    log = CleaningLog(rows_in=len(frame))
    frame = drop_duplicates(frame, log, key)
    frame = mask_impossible(frame, columns if nonnegative is None else nonnegative, log)
    if stuck:
        frame = mask_stuck(frame, columns, log, key)
    log.missing_before_fill = {column: int(frame[column].isna().sum()) for column in columns}
    frame = fill_short_gaps(frame, columns, log, key=key)
    log.missing_after_fill = {column: int(frame[column].isna().sum()) for column in columns}
    return frame, log
