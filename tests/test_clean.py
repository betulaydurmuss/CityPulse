import numpy as np
import pandas as pd

from pipeline.clean import (
    CleaningLog,
    clean_hourly,
    flag_outliers,
    mask_impossible,
    short_gap_mask,
    stuck_mask,
)


def _hours(values: list[float | None], plate: int = 26) -> pd.DataFrame:
    times = pd.date_range("2024-01-01", periods=len(values), freq="h", tz="UTC")
    return pd.DataFrame({"plate": plate, "time": times, "pm10": values})


def test_short_gap_mask_marks_only_runs_up_to_the_limit() -> None:
    series = pd.Series([1, None, None, None, 5, None, None, None, None, 10], dtype=float)
    mask = short_gap_mask(series, max_gap=3)
    assert mask.tolist() == [False, True, True, True, False, False, False, False, False, False]


def test_short_gap_mask_never_fills_edges() -> None:
    series = pd.Series([None, 2, 3, None], dtype=float)
    assert not short_gap_mask(series, max_gap=3).any()


def test_three_hour_gap_is_interpolated_and_flagged() -> None:
    frame, log = clean_hourly(_hours([10, None, None, None, 50]), ["pm10"])
    assert frame["pm10"].tolist() == [10, 20, 30, 40, 50]
    assert frame["is_imputed"].tolist() == [False, True, True, True, False]
    assert log.filled["pm10"] == 3


def test_four_hour_gap_is_left_missing() -> None:
    frame, log = clean_hourly(_hours([10, None, None, None, None, 60]), ["pm10"])
    assert frame["pm10"].isna().sum() == 4
    assert not frame["is_imputed"].any()
    assert log.missing_after_fill["pm10"] == 4


def test_missing_hours_in_the_index_count_as_gaps() -> None:
    frame = _hours([10, 20, 30, 40])
    frame = frame.drop(index=[1, 2])
    cleaned, _ = clean_hourly(frame, ["pm10"])
    assert len(cleaned) == 4
    assert cleaned["pm10"].tolist() == [10, 20, 30, 40]


def test_impossible_values_become_missing() -> None:
    frame = pd.DataFrame({"pm10": [20.0, 10.0, -1.0], "pm2_5": [10.0, 15.0, 5.0]})
    log = CleaningLog()
    cleaned = mask_impossible(frame, ["pm10", "pm2_5"], log)
    assert np.isnan(cleaned.loc[1, "pm10"]) and np.isnan(cleaned.loc[1, "pm2_5"])
    assert np.isnan(cleaned.loc[2, "pm10"])
    assert log.impossible_pairs_set_missing == 1
    assert log.negative_set_missing == 1


def test_duplicates_are_dropped() -> None:
    frame = pd.concat([_hours([1, 2]), _hours([1])])
    cleaned, log = clean_hourly(frame, ["pm10"])
    assert len(cleaned) == 2
    assert log.duplicates_dropped == 1


def test_outliers_are_flagged_per_city_and_kept() -> None:
    values = [10.0] * 20 + [500.0]
    frame = pd.DataFrame({"plate": 26, "pm10": values})
    flagged = flag_outliers(frame, ["pm10"])
    assert len(flagged) == len(frame)
    assert flagged["pm10_iqr"].sum() == 1
    assert flagged["pm10_z"].iloc[-1]


def test_stuck_sensor_runs_longer_than_six_hours_are_marked() -> None:
    series = pd.Series([1, 5, 5, 5, 5, 5, 5, 5, 2, 3, 3, 3, 3, 3, 3, 4], dtype=float)
    mask = stuck_mask(series, max_repeat=6)
    assert mask.tolist() == [False] + [True] * 7 + [False] * 8


def test_cleaning_by_station_keeps_series_apart() -> None:
    frame = pd.concat(
        [_hours([1, None, 3]).assign(station="a"), _hours([7, 8, 9]).assign(station="b")]
    )
    cleaned, _ = clean_hourly(frame.drop(columns="plate"), ["pm10"], key="station")
    assert cleaned.loc[cleaned["station"] == "a", "pm10"].tolist() == [1, 2, 3]
    assert cleaned.loc[cleaned["station"] == "b", "pm10"].tolist() == [7, 8, 9]
