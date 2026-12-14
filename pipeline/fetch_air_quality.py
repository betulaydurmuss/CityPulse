"""D1 — Modelled air quality from the Open-Meteo Air Quality API (CAMS).

Two pulls:
  * the six pilot cities, hourly, over the whole study period — the training
    data for forecasting and the input for anomaly detection;
  * all 81 provincial capitals for one reference year — annual means for the
    province clustering.

Values are CAMS model output, not measurements; the station network (D2) is
the reference that these are compared against.

Outputs:
    data/raw/air_quality/pilot_hourly.parquet
    data/raw/air_quality/provinces_<year>_hourly.parquet
"""

import argparse
import logging
from datetime import date

from pipeline.config import CROSS_SECTION_YEAR, PERIOD_END, PERIOD_START, PILOT_PLATES, RAW
from pipeline.open_meteo import fetch_hourly, province_centres

log = logging.getLogger(__name__)

URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
OUT_DIR = RAW / "air_quality"

POLLUTANTS = (
    "pm10",
    "pm2_5",
    "nitrogen_dioxide",
    "ozone",
    "sulphur_dioxide",
    "carbon_monoxide",
    "dust",
    "european_aqi",
    "us_aqi",
)


def fetch_pilot() -> None:
    centres = province_centres(sorted(PILOT_PLATES))
    frame = fetch_hourly(URL, centres, POLLUTANTS, PERIOD_START, PERIOD_END)
    frame.to_parquet(OUT_DIR / "pilot_hourly.parquet", index=False)
    log.info("air quality: %d pilot rows", len(frame))


def fetch_provinces(year: int) -> None:
    centres = province_centres()
    frame = fetch_hourly(URL, centres, POLLUTANTS, date(year, 1, 1), date(year, 12, 31))
    frame.to_parquet(OUT_DIR / f"provinces_{year}_hourly.parquet", index=False)
    log.info("air quality: %d province rows for %d", len(frame), year)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--skip-provinces", action="store_true")
    args = parser.parse_args(argv)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fetch_pilot()
    if not args.skip_provinces:
        fetch_provinces(CROSS_SECTION_YEAR)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
