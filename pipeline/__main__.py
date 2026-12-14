"""Run the KDD pipeline in dependency order: ``python -m pipeline``.

The fetch steps come first, boundaries before everything else because the
air quality, weather and OpenStreetMap steps place their data in provinces
and districts. The processing steps follow: cleaning, features, the province
table and the data quality report. ``--only fetch`` or ``--only process``
runs one half. Responses and finished
downloads stay on disk, so an interrupted run can simply be started again.
"""

import argparse
import logging
import time
from collections.abc import Callable
from functools import partial

from pipeline import (
    build_features,
    build_provinces,
    fetch_air_quality,
    fetch_boundaries,
    fetch_ibb_traffic,
    fetch_osm,
    fetch_population,
    fetch_stations,
    fetch_weather,
    fetch_wikipedia,
    preprocess,
    preprocess_stations,
    quality_report,
)

log = logging.getLogger("pipeline")

FETCH: dict[str, Callable[[], None]] = {
    "boundaries": fetch_boundaries.main,
    "population": fetch_population.main,
    "air_quality": partial(fetch_air_quality.main, []),
    "weather": fetch_weather.main,
    "osm": fetch_osm.main,
    "ibb_traffic": partial(fetch_ibb_traffic.main, []),
    "stations": partial(fetch_stations.main, []),
    "wikipedia": fetch_wikipedia.main,
}
PROCESS: dict[str, Callable[[], None]] = {
    "preprocess": partial(preprocess.main, []),
    "stations_preprocess": partial(preprocess_stations.main, []),
    "features": partial(build_features.main, []),
    "provinces": partial(build_provinces.main, []),
    "quality_report": partial(quality_report.main, []),
}
STEPS = FETCH | PROCESS
GROUPS = {"fetch": list(FETCH), "process": list(PROCESS)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch and process every CityPulse data source")
    names = [*STEPS, *GROUPS]
    parser.add_argument("--only", nargs="+", choices=names, help="run only these steps or groups")
    parser.add_argument("--skip", nargs="+", choices=STEPS, default=[], help="skip these steps")
    args = parser.parse_args()

    wanted = {step for name in args.only or [] for step in GROUPS.get(name, [name])}
    selected = [name for name in STEPS if (not wanted or name in wanted)]
    selected = [name for name in selected if name not in args.skip]
    for name in selected:
        started = time.monotonic()
        log.info("== %s", name)
        STEPS[name]()
        log.info("== %s finished in %.0f s", name, time.monotonic() - started)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
