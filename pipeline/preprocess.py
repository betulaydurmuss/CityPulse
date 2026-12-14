"""Clean the hourly series and reduce them to one row per city and day.

Inputs come from ``data/raw``; outputs:

- ``data/interim/air_quality_hourly.parquet`` and ``weather_hourly.parquet``:
  cleaned hourly values with an ``is_imputed`` flag and IQR / z-score outlier
  flags for every pollutant;
- ``data/processed/daily.parquet``: daily mean and maximum per pollutant and
  daily weather, one row per pilot city and local calendar day;
- ``data/interim/cleaning_log.json``: what each rule changed, read by the data
  quality report.

Days are local (Europe/Istanbul) because that is the day people live in and
the day the forecast is shown for. A daily value needs at least 18 of its 24
hours; with fewer, the day is left missing rather than averaged over a part
of it.
"""

import argparse
import json
import logging
from dataclasses import asdict

import numpy as np
import pandas as pd

from pipeline.clean import POLLUTANTS, clean_hourly, flag_outliers
from pipeline.config import INTERIM, PERIOD_END, PERIOD_START, PROCESSED, RAW

log = logging.getLogger(__name__)

LOCAL_TZ = "Europe/Istanbul"
MIN_HOURS_PER_DAY = 18
INDICES = ("dust", "european_aqi", "us_aqi")
WEATHER = (
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "wind_direction_10m",
    "surface_pressure",
    "boundary_layer_height",
)
WEATHER_NONNEGATIVE = tuple(column for column in WEATHER if column != "temperature_2m")


def local_day(times: pd.Series) -> pd.Series:
    days: pd.Series = times.dt.tz_convert(LOCAL_TZ).dt.tz_localize(None).dt.normalize()
    return days


def daily_air_quality(hourly: pd.DataFrame) -> pd.DataFrame:
    columns = [*POLLUTANTS, *INDICES]
    frame = hourly.assign(date=local_day(hourly["time"]))
    grouped = frame.groupby(["plate", "date"])
    means = grouped[columns].mean()
    maxima = grouped[list(POLLUTANTS) + ["european_aqi"]].max().add_suffix("_max")
    hours = grouped[columns].count()
    means = means.where(hours >= MIN_HOURS_PER_DAY)
    maxima = maxima.where(
        hours[list(POLLUTANTS) + ["european_aqi"]].to_numpy() >= MIN_HOURS_PER_DAY
    )
    imputed = grouped["is_imputed"].sum().rename("imputed_hours")
    return pd.concat([means, maxima, imputed], axis=1)


def daily_weather(hourly: pd.DataFrame) -> pd.DataFrame:
    frame = hourly.assign(date=local_day(hourly["time"]))
    radians = np.deg2rad(frame["wind_direction_10m"])
    # Direction is circular, so it is averaged as a vector: the mean of 350°
    # and 10° is north, not south.
    frame["wind_u"] = -frame["wind_speed_10m"] * np.sin(radians)
    frame["wind_v"] = -frame["wind_speed_10m"] * np.cos(radians)
    grouped = frame.groupby(["plate", "date"])
    daily = grouped.agg(
        temperature_mean=("temperature_2m", "mean"),
        temperature_min=("temperature_2m", "min"),
        temperature_max=("temperature_2m", "max"),
        humidity_mean=("relative_humidity_2m", "mean"),
        precipitation_sum=("precipitation", "sum"),
        wind_speed_mean=("wind_speed_10m", "mean"),
        wind_speed_max=("wind_speed_10m", "max"),
        wind_u=("wind_u", "mean"),
        wind_v=("wind_v", "mean"),
        pressure_mean=("surface_pressure", "mean"),
        blh_mean=("boundary_layer_height", "mean"),
        blh_min=("boundary_layer_height", "min"),
    )
    hours = grouped[list(WEATHER)].count()
    blh_enough = hours["boundary_layer_height"] >= MIN_HOURS_PER_DAY
    rest = [column for column in daily.columns if not column.startswith("blh")]
    weather_enough = hours.drop(columns="boundary_layer_height").min(axis=1) >= MIN_HOURS_PER_DAY
    daily[rest] = daily[rest].where(weather_enough, axis=0)
    daily[["blh_mean", "blh_min"]] = daily[["blh_mean", "blh_min"]].where(blh_enough, axis=0)
    daily["wind_direction_mean"] = (
        np.rad2deg(np.arctan2(-daily["wind_u"], -daily["wind_v"])) + 360
    ) % 360
    return daily


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    INTERIM.mkdir(parents=True, exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)

    air_raw = pd.read_parquet(RAW / "air_quality" / "pilot_hourly.parquet")
    air, air_log = clean_hourly(air_raw, [*POLLUTANTS, *INDICES])
    air = flag_outliers(air, POLLUTANTS)
    air.to_parquet(INTERIM / "air_quality_hourly.parquet", index=False)

    weather_raw = pd.read_parquet(RAW / "weather" / "pilot_hourly.parquet")
    weather, weather_log = clean_hourly(weather_raw, WEATHER, nonnegative=WEATHER_NONNEGATIVE)
    weather.to_parquet(INTERIM / "weather_hourly.parquet", index=False)

    daily = daily_air_quality(air).join(daily_weather(weather), how="outer").reset_index()
    # The last UTC hours of the period spill into a local day after it.
    in_period = daily["date"].between(pd.Timestamp(PERIOD_START), pd.Timestamp(PERIOD_END))
    daily = daily[in_period].reset_index(drop=True)
    daily.to_parquet(PROCESSED / "daily.parquet", index=False)

    flags = {
        column: {
            "iqr": int(air[f"{column}_iqr"].sum()),
            "z": int(air[f"{column}_z"].sum()),
        }
        for column in POLLUTANTS
    }
    report = {
        "air_quality": asdict(air_log),
        "weather": asdict(weather_log),
        "outlier_flags": flags,
    }
    (INTERIM / "cleaning_log.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8", newline="\n"
    )
    log.info(
        "preprocess: %d hourly air rows, %d weather rows, %d city-days",
        len(air),
        len(weather),
        len(daily),
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
