"""Write ``reports/data_quality.md`` from the outputs of the earlier steps.

The report is rebuilt on every run, so its numbers always describe the data
on disk: rows per source, missing shares, values filled, outliers flagged.
"""

import argparse
import json
import logging
from collections.abc import Iterable
from datetime import UTC, datetime

import geopandas as gpd
import pandas as pd
import pyarrow.parquet as pq

from pipeline.clean import MAX_GAP_HOURS, POLLUTANTS
from pipeline.config import INTERIM, PERIOD_END, PERIOD_START, PROCESSED, RAW, REPORTS
from pipeline.preprocess import MIN_HOURS_PER_DAY
from pipeline.provinces import PROVINCES

log = logging.getLogger(__name__)


def _table(header: Iterable[str], rows: Iterable[Iterable[object]]) -> list[str]:
    header = list(header)
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return lines


def _pct(part: float, whole: float) -> str:
    return f"{100 * part / whole:.2f}%" if whole else "–"


def _rows(path: str) -> int:
    rows: int = pq.ParquetFile(RAW / path).metadata.num_rows
    return rows


def sources_section() -> list[str]:
    traffic_files = sorted((RAW / "ibb_traffic").glob("traffic_*.parquet"))
    traffic_rows = sum(pq.ParquetFile(f).metadata.num_rows for f in traffic_files)
    population = pd.read_csv(RAW / "tuik" / "population_provinces.csv")
    provinces = gpd.read_file(RAW / "geo" / "provinces.geojson")
    districts = gpd.read_file(RAW / "geo" / "districts.geojson")
    rows = [
        (
            "D1 Air quality, 81 provincial capitals (hourly)",
            f"{_rows('air_quality/hourly.parquet'):,}",
        ),
        (
            "D1 Air quality, 81 capitals 2025 (hourly)",
            f"{_rows('air_quality/provinces_2025_hourly.parquet'):,}",
        ),
        ("D3 Weather, 81 provincial capitals (hourly)", f"{_rows('weather/hourly.parquet'):,}"),
        (f"D4 İBB traffic, {len(traffic_files)} months (cell-hours)", f"{traffic_rows:,}"),
        ("D6 OpenStreetMap POIs", f"{_rows('osm/pois.parquet'):,}"),
        ("D6 OpenStreetMap green areas", f"{_rows('osm/green_areas.parquet'):,}"),
        ("D7 Population (province-years)", f"{len(population):,}"),
        ("Boundaries: provinces / districts", f"{len(provinces)} / {len(districts)}"),
    ]
    return ["## Rows per source", "", *_table(["Source", "Rows"], rows)]


def cleaning_section() -> list[str]:
    log_data = json.loads((INTERIM / "cleaning_log.json").read_text(encoding="utf-8"))
    lines = ["## Cleaning the hourly series", ""]
    for name, label in (("air_quality", "Air quality (D1)"), ("weather", "Weather (D3)")):
        entry = log_data[name]
        total = entry["rows_in"]
        lines += [
            f"### {label}",
            "",
            f"{total:,} hourly rows in; {entry['duplicates_dropped']} duplicates dropped; "
            f"{entry['negative_set_missing']} impossible negative values set to missing"
            + (
                f"; {entry['impossible_pairs_set_missing']} hours with PM2.5 above PM10 "
                "set to missing."
                if name == "air_quality"
                else "."
            ),
            "",
            *_table(
                [
                    "Variable",
                    "Missing before",
                    "Filled (gaps ≤ 3 h)",
                    "Missing after",
                    "Missing after, share",
                ],
                (
                    (
                        column,
                        entry["missing_before_fill"][column],
                        entry["filled"][column],
                        entry["missing_after_fill"][column],
                        _pct(entry["missing_after_fill"][column], total),
                    )
                    for column in entry["missing_before_fill"]
                ),
            ),
            "",
        ]
    flags = log_data["outlier_flags"]
    total = log_data["air_quality"]["rows_in"]
    lines += [
        "### Outliers flagged, not removed",
        "",
        "Computed per city over the whole period. These hours stay in the data; "
        "the anomaly module decides what they mean.",
        "",
        *_table(
            ["Pollutant", "IQR (1.5 × IQR)", "z-score (\\|z\\| > 3)"],
            (
                (
                    column,
                    f"{flags[column]['iqr']:,} ({_pct(flags[column]['iqr'], total)})",
                    f"{flags[column]['z']:,}",
                )
                for column in POLLUTANTS
            ),
        ),
        "",
    ]
    return lines


def daily_section() -> list[str]:
    daily = pd.read_parquet(PROCESSED / "daily.parquet")
    names = {p.plate: p.name for p in PROVINCES}
    missing = daily.drop(columns=["plate", "date"]).isna().groupby(daily["plate"]).sum()
    gaps = missing.loc[:, missing.sum() > 0]
    lines = [
        "## Daily table",
        "",
        f"{len(daily):,} city-days. A daily value needs {MIN_HOURS_PER_DAY} of 24 hours; "
        "days are local (Europe/Istanbul).",
        "",
    ]
    if gaps.empty:
        return [*lines, "No daily value is missing."]
    rows = [(names.get(int(str(plate)), plate), *row) for plate, row in gaps.iterrows()]
    return [*lines, "Missing days per city:", "", *_table(["City", *gaps.columns], rows)]


def stations_section() -> list[str]:
    path = INTERIM / "stations_log.json"
    if not path.exists():
        return ["## Station readings (D2)", "", "Not fetched yet."]
    data = json.loads(path.read_text(encoding="utf-8"))
    cleaning = data["cleaning"]
    years = sorted(data["station_years_kept"]["pm10"])
    rows = [
        (
            column,
            cleaning["stuck_set_missing"].get(column, 0),
            cleaning["filled"].get(column, 0),
            *(
                f"{data['station_years_kept'][column].get(y, 0)} / "
                f"{data['station_years_measured'][column].get(y, 0)}"
                for y in years
            ),
        )
        for column in cleaning["missing_before_fill"]
    ]
    return [
        "## Station readings (D2)",
        "",
        f"{data['stations']} fixed stations within 30 km of the six capitals, "
        f"{data['stations_with_data']} with readings; {cleaning['rows_in']:,} station-hours. "
        f"{cleaning['duplicates_dropped']} duplicates dropped, "
        f"{cleaning['negative_set_missing']} negative values and "
        f"{cleaning['impossible_pairs_set_missing']:,} hours with PM2.5 above PM10 set to missing.",
        "",
        "A reading unchanged for more than six hours counts as a stuck sensor. A station "
        "missing more than 25% of a year's hours for a pollutant is left out of that "
        "year's city value; the last columns show stations kept / stations measuring.",
        "",
        *_table(["Pollutant", "Stuck hours removed", "Filled (gaps ≤ 3 h)", *years], rows),
    ]


def provinces_section() -> list[str]:
    fills = json.loads((INTERIM / "province_fills.json").read_text(encoding="utf-8"))
    table = pd.read_parquet(PROCESSED / "provinces.parquet")
    lines = [
        "## Province table (81 rows)",
        "",
        f"{table.shape[1] - 3} numeric indicators. Missing values are filled with the median "
        "of the province's NUTS-1 region.",
        "",
    ]
    if fills:
        lines += _table(["Indicator", "Values filled"], sorted(fills.items()))
    else:
        lines.append("No indicator needed filling.")
    return lines


def known_issues() -> list[str]:
    return [
        "## Known issues",
        "",
        "- **Boundary layer height has no values for 2024-01-01 to 2024-06-30** in any "
        "ERA5 model Open-Meteo serves. The gap is far longer than the "
        f"{MAX_GAP_HOURS}-hour limit, so it is left missing here; the forecasting step "
        "fills it from training data only and says so in its model card.",
        "- **OpenStreetMap coverage is uneven.** Mapped bus stops per km² range from "
        "near zero to 2.8 (İstanbul); some of that gap is mapping effort, not transit. "
        "Transit indicators are read with that in mind.",
        "- **Air quality D1 is modelled** (CAMS, about 11 km). The comparison with the "
        "stations is in `reports/model_vs_station.csv` and the anomaly model card.",
        "- **İBB traffic ends in January 2025**, the last month İBB has published.",
    ]


def build() -> str:
    generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Data quality report",
        "",
        f"Generated {generated} by `python -m pipeline.quality_report`. "
        f"Study period {PERIOD_START} to {PERIOD_END}.",
        "",
        *sources_section(),
        "",
        *cleaning_section(),
        *daily_section(),
        "",
        *stations_section(),
        "",
        *provinces_section(),
        "",
        *known_issues(),
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "data_quality.md").write_text(build(), encoding="utf-8", newline="\n")
    log.info("wrote %s", REPORTS / "data_quality.md")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
