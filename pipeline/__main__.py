"""Run every fetch step in dependency order: ``python -m pipeline``.

Boundaries come first because the air quality, weather and OpenStreetMap
steps place their data in provinces and districts. Responses and finished
downloads stay on disk, so an interrupted run can simply be started again.
"""

import argparse
import logging
import time
from collections.abc import Callable
from functools import partial

from pipeline import (
    fetch_air_quality,
    fetch_boundaries,
    fetch_ibb_traffic,
    fetch_osm,
    fetch_population,
    fetch_weather,
    fetch_wikipedia,
)

log = logging.getLogger("pipeline")

STEPS: dict[str, Callable[[], None]] = {
    "boundaries": fetch_boundaries.main,
    "population": fetch_population.main,
    "air_quality": partial(fetch_air_quality.main, []),
    "weather": fetch_weather.main,
    "osm": fetch_osm.main,
    "ibb_traffic": partial(fetch_ibb_traffic.main, []),
    "wikipedia": fetch_wikipedia.main,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch every CityPulse data source")
    parser.add_argument("--only", nargs="+", choices=STEPS, help="run only these steps")
    parser.add_argument("--skip", nargs="+", choices=STEPS, default=[], help="skip these steps")
    args = parser.parse_args()

    selected = [name for name in STEPS if (not args.only or name in args.only)]
    selected = [name for name in selected if name not in args.skip]
    for name in selected:
        started = time.monotonic()
        log.info("== %s", name)
        STEPS[name]()
        log.info("== %s finished in %.0f s", name, time.monotonic() - started)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
