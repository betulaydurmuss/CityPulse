"""Daily features for the forecasting models (KDD step 3: transformation).

Every row describes what is known at the end of one local day in one city:
that day's pollutant levels and weather, the levels on earlier days, rolling
means that end on that day, and calendar flags. Nothing in a row looks past
its own date, so a model may use any column to predict a later day without
leaking the answer.

Horizon-specific targets (tomorrow, in two days, ...) are attached by the
forecasting step, which also owns the train/test split and every statistic
learned from training data.
"""

import argparse
import logging

import holidays
import pandas as pd

from pipeline.config import PROCESSED

log = logging.getLogger(__name__)

TARGETS = ("pm2_5", "european_aqi")
LAGGED = (*TARGETS, "pm10", "nitrogen_dioxide", "ozone", "dust")
LAGS = (1, 2, 3, 7)
WINDOWS = (3, 7)
HEATING_MONTHS = frozenset({11, 12, 1, 2, 3})


def add_history(frame: pd.DataFrame) -> pd.DataFrame:
    """Lags and rolling means per city. Assumes one row per city and day."""
    frame = frame.sort_values(["plate", "date"]).copy()
    grouped = frame.groupby("plate", sort=False)
    new: dict[str, pd.Series] = {}
    for column in LAGGED:
        for lag in LAGS:
            new[f"{column}_lag{lag}"] = grouped[column].shift(lag)
    for column in TARGETS:
        for window in WINDOWS:
            new[f"{column}_mean{window}"] = grouped[column].transform(
                lambda s, w=window: s.rolling(w, min_periods=w).mean()
            )
    return pd.concat([frame, pd.DataFrame(new, index=frame.index)], axis=1)


def add_calendar(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    dates = frame["date"].dt
    years = range(int(dates.year.min()), int(dates.year.max()) + 2)
    turkish_holidays = holidays.country_holidays("TR", years=years)
    frame["day_of_week"] = dates.day_of_week
    frame["month"] = dates.month
    frame["day_of_year"] = dates.day_of_year
    frame["is_weekend"] = dates.day_of_week >= 5
    frame["is_holiday"] = frame["date"].dt.date.map(lambda day: day in turkish_holidays)
    frame["is_heating_season"] = dates.month.isin(HEATING_MONTHS)
    return frame


def build(daily: pd.DataFrame) -> pd.DataFrame:
    full = pd.MultiIndex.from_product(
        [sorted(daily["plate"].unique()), pd.date_range(daily["date"].min(), daily["date"].max())],
        names=["plate", "date"],
    )
    # Reindex so a missing day shows up as a gap instead of shifting the lags.
    daily = daily.set_index(["plate", "date"]).reindex(full).reset_index()
    return add_calendar(add_history(daily))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    daily = pd.read_parquet(PROCESSED / "daily.parquet")
    features = build(daily)
    features.to_parquet(PROCESSED / "features_daily.parquet", index=False)
    log.info("features: %d rows, %d columns", len(features), features.shape[1])


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
