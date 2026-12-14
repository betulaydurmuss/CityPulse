import pandas as pd

from pipeline.build_features import add_calendar, build


def _daily(values: list[float], plate: int = 26, start: str = "2024-01-01") -> pd.DataFrame:
    dates = pd.date_range(start, periods=len(values))
    return pd.DataFrame(
        {
            "plate": plate,
            "date": dates,
            "pm2_5": values,
            "european_aqi": values,
            "pm10": values,
            "nitrogen_dioxide": values,
            "ozone": values,
            "dust": values,
        }
    )


def test_lags_look_only_backwards() -> None:
    features = build(_daily([float(i) for i in range(10)]))
    row = features.iloc[8]
    assert row["pm2_5"] == 8
    assert row["pm2_5_lag1"] == 7
    assert row["pm2_5_lag7"] == 1
    assert row["pm2_5_mean3"] == 7


def test_lags_do_not_cross_cities() -> None:
    frame = pd.concat([_daily([1.0, 2.0], plate=6), _daily([10.0, 20.0], plate=26)])
    features = build(frame)
    first_of_second_city = features[features["plate"] == 26].iloc[0]
    assert pd.isna(first_of_second_city["pm2_5_lag1"])


def test_missing_day_becomes_a_gap_not_a_shift() -> None:
    frame = _daily([1.0, 2.0, 3.0, 4.0]).drop(index=2)
    features = build(frame)
    assert len(features) == 4
    assert pd.isna(features.iloc[3]["pm2_5_lag1"])
    assert features.iloc[3]["pm2_5_lag2"] == 2


def test_calendar_flags() -> None:
    frame = pd.DataFrame({"date": pd.to_datetime(["2025-03-30", "2025-07-02", "2025-11-15"])})
    flags = add_calendar(frame)
    assert flags["is_holiday"].tolist() == [True, False, False]
    assert flags["is_heating_season"].tolist() == [True, False, True]
    assert flags["is_weekend"].tolist() == [True, False, True]
