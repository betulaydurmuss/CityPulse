"""Supervised rows for the direct multi-step forecast.

A row is a forecast made at the end of day t for day t + h in one city:

- history known at t: the target today, its lags and rolling means, and the
  lags of the other pollutants (``pipeline.build_features``);
- the weather on the target day. In training this is the ERA5 reanalysis; in
  production the same columns come from the Open-Meteo forecast. Training on
  observed weather is the usual "perfect prognosis" setup and is stated in the
  model card, because forecast weather is less accurate than reanalysis;
- calendar flags of the target day;
- the city, one-hot.

The split is by target date: the last six months are the test set and are
never used for fitting, tuning or any statistic.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pipeline.build_features import LAGGED, LAGS, WINDOWS

HORIZONS = range(1, 8)
TARGETS = ("pm2_5", "european_aqi")
TEST_START = pd.Timestamp("2026-06-01")
WEATHER = (
    "temperature_mean",
    "temperature_max",
    "humidity_mean",
    "precipitation_sum",
    "wind_speed_mean",
    "wind_u",
    "wind_v",
    "pressure_mean",
    "blh_mean",
)
CALENDAR = ("day_of_week", "month", "is_weekend", "is_holiday", "is_heating_season")


def history_columns(target: str) -> list[str]:
    columns = [target]
    columns += [f"{column}_lag{lag}" for column in LAGGED for lag in LAGS]
    columns += [f"{target}_mean{window}" for window in WINDOWS]
    return columns


@dataclass
class Rows:
    x: pd.DataFrame
    y: pd.Series
    meta: pd.DataFrame  # plate, origin date, target date, persistence, seasonal naive

    def split(self) -> tuple["Rows", "Rows"]:
        test = self.meta["target_date"] >= TEST_START
        return self.take(~test), self.take(test)

    def take(self, mask: pd.Series) -> "Rows":
        return Rows(self.x[mask], self.y[mask], self.meta[mask])


def design(features: pd.DataFrame, target: str, horizon: int) -> Rows:
    """Every (city, origin day) row, including those whose target is unknown:
    the live forecast predicts exactly those."""
    frame = features.sort_values(["plate", "date"]).reset_index(drop=True)
    grouped = frame.groupby("plate", sort=False)

    ahead = {f"{column}_target_day": grouped[column].shift(-horizon) for column in WEATHER}
    ahead |= {f"{column}_target_day": grouped[column].shift(-horizon) for column in CALENDAR}
    x = pd.concat([frame[history_columns(target)], pd.DataFrame(ahead, index=frame.index)], axis=1)
    x = x.join(pd.get_dummies(frame["plate"], prefix="city", dtype=float))
    for column in x.columns:
        if x[column].dtype == bool or x[column].dtype == object:
            x[column] = x[column].astype(float)

    y = grouped[target].shift(-horizon).rename("y")
    # Seasonal naive: the same weekday one week before the target day. For
    # horizon h that is 7 - h days before the origin (h = 7 gives today).
    seasonal = grouped[target].shift(7 - horizon) if horizon < 7 else frame[target]
    meta = pd.DataFrame(
        {
            "plate": frame["plate"],
            "origin_date": frame["date"],
            "target_date": frame["date"] + pd.Timedelta(days=horizon),
            "persistence": frame[target],
            "seasonal_naive": seasonal,
        }
    )
    return Rows(x, y, meta)


def make_rows(features: pd.DataFrame, target: str, horizon: int) -> Rows:
    """Rows for training and testing: target and both baselines known."""
    rows = design(features, target, horizon)
    keep = rows.y.notna() & rows.meta["persistence"].notna() & rows.meta["seasonal_naive"].notna()
    return rows.take(keep)


class TrainOnlyImputer:
    """Fill the target-day boundary layer height from training data only.

    ERA5 has no boundary layer height for 2024-01 to 2024-06. The gap is
    filled with the training median for the same city and calendar month and
    a flag column records every filled row. Anything else still missing gets
    the training column median.
    """

    column = "blh_mean_target_day"

    def fit(self, x: pd.DataFrame, meta: pd.DataFrame) -> "TrainOnlyImputer":
        keys = pd.DataFrame({"plate": meta["plate"], "month": meta["target_date"].dt.month})
        self.climatology = x[self.column].groupby([keys["plate"], keys["month"]]).median()
        self.medians = x.median(numeric_only=True)
        return self

    def transform(self, x: pd.DataFrame, meta: pd.DataFrame) -> pd.DataFrame:
        x = x.copy()
        missing = x[self.column].isna()
        index = pd.MultiIndex.from_arrays([meta["plate"], meta["target_date"].dt.month])
        fill = pd.Series(self.climatology.reindex(index).to_numpy(), index=x.index)
        x[self.column] = x[self.column].fillna(fill)
        x["blh_imputed"] = missing.astype(float)
        filled: pd.DataFrame = x.fillna(self.medians)
        return filled


def winsor_limits(y: pd.Series) -> tuple[float, float]:
    low, high = np.nanquantile(y, [0.01, 0.99])
    return float(low), float(high)
