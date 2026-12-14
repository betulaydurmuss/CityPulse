import numpy as np
import pandas as pd

from ml.forecasting.dataset import TEST_START, TrainOnlyImputer, make_rows, winsor_limits
from ml.forecasting.models import category, scores
from pipeline.build_features import build


def _features(days: int = 60, start: str = "2026-05-01") -> pd.DataFrame:
    dates = pd.date_range(start, periods=days)
    frames = []
    for plate in (6, 26):
        values = np.arange(days, dtype=float) + plate
        frames.append(
            pd.DataFrame(
                {
                    "plate": plate,
                    "date": dates,
                    "pm2_5": values,
                    "european_aqi": values,
                    "pm10": values,
                    "nitrogen_dioxide": values,
                    "ozone": values,
                    "dust": values,
                    "temperature_mean": 20.0,
                    "temperature_max": 25.0,
                    "humidity_mean": 50.0,
                    "precipitation_sum": 0.0,
                    "wind_speed_mean": values / 10,
                    "wind_u": 1.0,
                    "wind_v": 1.0,
                    "pressure_mean": 1000.0,
                    "blh_mean": 500.0,
                }
            )
        )
    return build(pd.concat(frames, ignore_index=True))


def test_target_is_h_days_ahead_and_weather_is_the_target_day() -> None:
    rows = make_rows(_features(), "pm2_5", 3)
    first = rows.meta.index[0]
    assert rows.y.loc[first] == rows.meta.loc[first, "persistence"] + 3
    assert rows.x.loc[first, "wind_speed_mean_target_day"] == rows.y.loc[first] / 10
    assert (rows.meta["target_date"] - rows.meta["origin_date"]).dt.days.eq(3).all()


def test_seasonal_naive_is_same_weekday_a_week_before_target() -> None:
    rows = make_rows(_features(), "pm2_5", 2)
    assert (rows.y - rows.meta["seasonal_naive"]).eq(7).all()


def test_rows_never_mix_cities() -> None:
    rows = make_rows(_features(), "pm2_5", 1)
    assert (rows.y - rows.meta["persistence"]).eq(1).all()


def test_split_is_by_target_date() -> None:
    train, test = make_rows(_features(), "pm2_5", 1).split()
    assert train.meta["target_date"].max() < TEST_START <= test.meta["target_date"].min()


def test_imputer_learns_only_from_training_rows() -> None:
    rows = make_rows(_features(), "pm2_5", 1)
    train, test = rows.split()
    x_train = train.x.copy()
    x_train["blh_mean_target_day"] = 400.0
    x_test = test.x.copy()
    x_test["blh_mean_target_day"] = np.nan
    imputer = TrainOnlyImputer().fit(x_train, train.meta)
    filled = imputer.transform(x_test, test.meta)
    assert filled["blh_mean_target_day"].notna().all()
    assert filled["blh_imputed"].eq(1).all()


def test_winsor_limits_and_scores() -> None:
    low, high = winsor_limits(pd.Series(np.arange(101, dtype=float)))
    assert (low, high) == (1.0, 99.0)
    result = scores(np.array([5.0, 15.0]), np.array([5.0, 25.0]), "pm2_5")
    assert result["mae"] == 5.0
    assert result["category_accuracy"] == 0.5
    assert category(np.array([9.9, 10.0, 80.0]), "pm2_5").tolist() == [0, 1, 5]
