"""Clean measured station readings (D2) and reduce them to city days.

Rules on top of the ones in ``pipeline.clean``:

- a reading repeated unchanged for more than six hours is a stuck sensor and
  is set to missing;
- a station whose pollutant is missing for more than 25% of a year's hours is
  left out of the city value for that pollutant and year;
- a station-day needs 18 of 24 hours, like the modelled data;
- the city value for a day is the mean over the stations that qualify.

Outputs: ``data/processed/stations_daily.parquet`` (one row per pilot city
and day, with the number of stations behind each pollutant) and
``data/interim/stations_log.json`` for the quality report.
"""

import argparse
import json
import logging
from dataclasses import asdict

import pandas as pd

from pipeline.clean import clean_hourly
from pipeline.config import INTERIM, PERIOD_END, PERIOD_START, PROCESSED, RAW
from pipeline.preprocess import MIN_HOURS_PER_DAY, local_day

log = logging.getLogger(__name__)

POLLUTANTS = (
    "pm10",
    "pm2_5",
    "nitrogen_dioxide",
    "ozone",
    "sulphur_dioxide",
    "carbon_monoxide",
)
MAX_MISSING_SHARE = 0.25


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    folder = RAW / "stations"
    stations = pd.read_csv(folder / "stations.csv")
    frames = [pd.read_parquet(path) for path in sorted(folder.glob("*/*.parquet"))]
    readings = pd.concat([frame for frame in frames if not frame.empty], ignore_index=True)
    start = pd.Timestamp(PERIOD_START, tz="Europe/Istanbul").tz_convert("UTC")
    end = pd.Timestamp(PERIOD_END, tz="Europe/Istanbul").tz_convert("UTC") + pd.Timedelta(days=1)
    readings = readings[(readings["time"] >= start) & (readings["time"] < end)]
    return stations, readings[["time", "station_id", *POLLUTANTS]]


def coverage(hourly: pd.DataFrame) -> pd.DataFrame:
    """Share of hours observed per station, pollutant and year, counted over
    the whole year (or the part of it inside the study period)."""
    frame = hourly.assign(year=hourly["time"].dt.tz_convert("Europe/Istanbul").dt.year)
    observed = frame.groupby(["station_id", "year"])[list(POLLUTANTS)].count()
    hours = frame.groupby("year")["time"].agg(
        lambda t: (t.max() - t.min()).total_seconds() / 3600 + 1
    )
    return observed.div(hours.reindex(observed.index.get_level_values("year")).to_numpy(), axis=0)


def city_daily(hourly: pd.DataFrame, stations: pd.DataFrame, keep: pd.DataFrame) -> pd.DataFrame:
    frame = hourly.assign(
        date=local_day(hourly["time"]),
        year=hourly["time"].dt.tz_convert("Europe/Istanbul").dt.year,
    )
    grouped = frame.groupby(["station_id", "date"])
    daily = (
        grouped[list(POLLUTANTS)]
        .mean()
        .where(grouped[list(POLLUTANTS)].count() >= MIN_HOURS_PER_DAY)
    )
    daily = daily.reset_index()
    daily["year"] = daily["date"].dt.year
    qualified = keep.reindex(pd.MultiIndex.from_frame(daily[["station_id", "year"]])).fillna(False)
    daily[list(POLLUTANTS)] = daily[list(POLLUTANTS)].where(qualified.to_numpy())
    daily = daily.merge(stations[["station_id", "plate"]], on="station_id")
    by_city = daily.groupby(["plate", "date"])[list(POLLUTANTS)]
    result = by_city.mean().join(by_city.count().add_prefix("stations_"))
    return result.reset_index()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    stations, raw = load()
    hourly, cleaning = clean_hourly(raw, POLLUTANTS, key="station_id", stuck=True)

    share = coverage(raw)
    keep = share >= 1 - MAX_MISSING_SHARE
    daily = city_daily(hourly, stations, keep)
    # The anomaly worker repeats the same station choice on new readings.
    keep.reset_index().to_parquet(INTERIM / "stations_keep.parquet", index=False)
    daily.to_parquet(PROCESSED / "stations_daily.parquet", index=False)

    kept = keep.groupby("year").sum()
    measured = (share > 0).groupby("year").sum()
    report = {
        "stations": len(stations),
        "stations_with_data": int(raw["station_id"].nunique()),
        "cleaning": asdict(cleaning),
        "station_years_measured": measured.to_dict(),
        "station_years_kept": kept.to_dict(),
    }
    (INTERIM / "stations_log.json").write_text(
        json.dumps(report, indent=2, default=int), encoding="utf-8", newline="\n"
    )
    log.info("stations: %d readings cleaned, %d city-days", len(hourly), len(daily))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
