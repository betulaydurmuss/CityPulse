"""D3 — Meteorology from the Open-Meteo Historical Weather API (ERA5).

Wind, temperature, humidity, rain, pressure and boundary layer height are the
explanatory variables of the air quality forecast: low wind and a shallow
boundary layer trap pollution, rain washes it out.

Output: data/raw/weather/pilot_hourly.parquet
"""

import logging

from pipeline.config import PERIOD_END, PERIOD_START, PILOT_PLATES, RAW
from pipeline.open_meteo import fetch_hourly, province_centres

log = logging.getLogger(__name__)

URL = "https://archive-api.open-meteo.com/v1/archive"
OUT_DIR = RAW / "weather"

VARIABLES = (
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "wind_direction_10m",
    "surface_pressure",
    "boundary_layer_height",
)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    centres = province_centres(sorted(PILOT_PLATES))
    frame = fetch_hourly(
        URL, centres, VARIABLES, PERIOD_START, PERIOD_END, extra={"models": "era5"}
    )
    frame.to_parquet(OUT_DIR / "pilot_hourly.parquet", index=False)
    log.info("weather: %d rows", len(frame))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
