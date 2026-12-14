"""D4 — Istanbul hourly traffic density from İBB Open Data.

İBB publishes one CSV per month: for every geohash cell (about 1.2 × 0.6 km)
and hour, the minimum, maximum and average speed and the number of vehicles.
Only the months inside the study period are fetched. Each CSV (~140 MB) is
converted to a compact Parquet file and then removed.

Licence: İBB Open Data Licence.
Output: data/raw/ibb_traffic/traffic_<yyyymm>.parquet
"""

import argparse
import logging
import re

import pandas as pd

from pipeline import http
from pipeline.config import PERIOD_END, PERIOD_START, RAW

log = logging.getLogger(__name__)

CKAN = "https://data.ibb.gov.tr/api/3/action/package_show"
DATASET = "hourly-traffic-density-data-set"
OUT_DIR = RAW / "ibb_traffic"

COLUMNS = {
    "DATE_TIME": "time",
    "LATITUDE": "lat",
    "LONGITUDE": "lon",
    "GEOHASH": "geohash",
    "MINIMUM_SPEED": "min_speed",
    "MAXIMUM_SPEED": "max_speed",
    "AVERAGE_SPEED": "avg_speed",
    "NUMBER_OF_VEHICLES": "vehicles",
}


def monthly_resources() -> dict[str, str]:
    """Map yyyymm to the CSV download URL."""
    package = http.get_json(CKAN, params={"id": DATASET}, use_cache=False)["result"]
    resources = {}
    for resource in package["resources"]:
        match = re.search(r"traffic_density_(\d{6})\.csv$", resource["url"])
        if match:
            resources[match.group(1)] = resource["url"]
    return resources


def in_period(month: str) -> bool:
    first = PERIOD_START.strftime("%Y%m")
    last = PERIOD_END.strftime("%Y%m")
    return first <= month <= last


def convert(csv_path: str, parquet_path: str) -> int:
    frame = pd.read_csv(csv_path, usecols=list(COLUMNS), encoding="utf-8-sig")
    frame = frame.rename(columns=COLUMNS)
    # The source clock is local time; store UTC like every other series.
    frame["time"] = (
        pd.to_datetime(frame["time"]).dt.tz_localize("Europe/Istanbul").dt.tz_convert("UTC")
    )
    frame["geohash"] = frame["geohash"].astype("category")
    for column in ("min_speed", "max_speed", "avg_speed", "vehicles"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce").astype("Int32")
    frame[["lat", "lon"]] = frame[["lat", "lon"]].astype("float32")
    frame.to_parquet(parquet_path, index=False)
    return len(frame)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Fetch İBB hourly traffic density")
    parser.add_argument("--keep-csv", action="store_true", help="keep the monthly CSV files")
    args = parser.parse_args(argv)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    resources = {month: url for month, url in monthly_resources().items() if in_period(month)}
    log.info("ibb traffic: %d months inside the study period", len(resources))

    for month, url in sorted(resources.items()):
        parquet_path = OUT_DIR / f"traffic_{month}.parquet"
        if parquet_path.exists():
            continue
        csv_path = http.download(url, OUT_DIR / "csv" / f"traffic_density_{month}.csv")
        rows = convert(str(csv_path), str(parquet_path))
        if not args.keep_csv:
            csv_path.unlink()
        log.info("ibb traffic: %s converted, %d rows", month, rows)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
