"""One row per province: the cross-section the clustering step reads.

Indicators and their years:

- population and density, TÜİK ADNKS 2025;
- annual means of the six pollutants and the share of days whose European AQI
  stays good or fair, CAMS 2025, at the provincial capital;
- facilities per 100,000 people and transit stops per km², OpenStreetMap
  (extract date);
- green space per person in m², OpenStreetMap parks and gardens.

The Provincial Life Index (2015) is joined when its tables are in
``data/manual/tuik``. Missing values are filled with the median of the
province's NUTS-1 region, and every fill is counted for the quality report.
"""

import argparse
import json
import logging

import geopandas as gpd
import pandas as pd

from pipeline.clean import POLLUTANTS
from pipeline.config import CROSS_SECTION_YEAR, INTERIM, PROCESSED, RAW
from pipeline.preprocess import local_day

log = logging.getLogger(__name__)

EQUAL_AREA = "+proj=laea +lat_0=39 +lon_0=35 +datum=WGS84 +units=m"
# European AQI bands: 0-20 good, 20-40 fair, then moderate and worse.
GOOD_OR_FAIR_AQI = 40
PER_100K = (
    "hospital",
    "clinic",
    "pharmacy",
    "school",
    "kindergarten",
    "university",
    "library",
    "museum",
    "theatre",
    "cinema",
    "restaurant",
    "cafe",
    "park",
    "historic",
    "attraction",
)
TRANSIT = ("bus_stop", "rail_station", "ferry_terminal")


def population(year: int) -> pd.DataFrame:
    table = pd.read_csv(RAW / "tuik" / "population_provinces.csv")
    return table.loc[table["year"] == year, ["plate", "population"]]


def annual_air_quality() -> pd.DataFrame:
    hourly = pd.read_parquet(RAW / "air_quality" / "provinces_2025_hourly.parquet")
    means = hourly.groupby("plate")[list(POLLUTANTS)].mean().add_suffix("_mean")
    daily_aqi = (
        hourly.assign(date=local_day(hourly["time"]))
        .groupby(["plate", "date"])["european_aqi"]
        .mean()
    )
    good = daily_aqi.le(GOOD_OR_FAIR_AQI).groupby("plate").mean().rename("good_aqi_day_share")
    return means.join(good)


def facilities() -> pd.DataFrame:
    pois = pd.read_parquet(RAW / "osm" / "pois.parquet", columns=["plate", "category"])
    return pois.pivot_table(index="plate", columns="category", aggfunc="size", fill_value=0)


def green_area_m2() -> pd.Series:
    green = gpd.read_parquet(RAW / "osm" / "green_areas.parquet").to_crs(EQUAL_AREA)
    # Parks inside gardens and gardens inside parks would be counted twice
    # without the dissolve.
    merged = green[["plate", "geometry"]].dissolve(by="plate")
    area: pd.Series = merged.geometry.area.rename("green_m2")
    return area


def build() -> tuple[pd.DataFrame, dict[str, int]]:
    provinces = gpd.read_file(RAW / "geo" / "provinces.geojson")
    table = pd.DataFrame(provinces[["plate", "name", "nuts1", "area_km2"]]).set_index("plate")
    table = table.join(population(CROSS_SECTION_YEAR).set_index("plate"))
    table["density"] = table["population"] / table["area_km2"]
    table = table.join(annual_air_quality())

    counts = facilities().reindex(table.index, fill_value=0)
    per_person = table["population"] / 100_000
    for category in PER_100K:
        table[f"{category}_per_100k"] = counts.get(category, 0) / per_person
    table["transit_stops_per_km2"] = (
        counts[[c for c in TRANSIT if c in counts]].sum(axis=1) / table["area_km2"]
    )
    table["green_m2_per_person"] = (
        green_area_m2().reindex(table.index, fill_value=0) / table["population"]
    )

    numeric = list(table.select_dtypes("number").columns)
    missing = table[numeric].isna()
    fills = {str(column): int(count) for column, count in missing.sum().items() if count}
    table[numeric] = table[numeric].fillna(table.groupby("nuts1")[numeric].transform("median"))
    return table.reset_index(), fills


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    table, fills = build()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    table.to_parquet(PROCESSED / "provinces.parquet", index=False)
    (INTERIM / "province_fills.json").write_text(
        json.dumps(fills, indent=2), encoding="utf-8", newline="\n"
    )
    log.info(
        "provinces: %d rows, %d columns, %d values filled",
        len(table),
        table.shape[1],
        sum(fills.values()),
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    main()
