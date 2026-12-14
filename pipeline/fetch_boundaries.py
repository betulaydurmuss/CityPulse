"""Province and district boundaries, plus the centre point of each province.

Boundaries come from geoBoundaries (gbOpen, ODbL, derived from OpenStreetMap).
Province centres are the coordinates of each provincial capital on Wikidata;
they are the points at which air quality and weather are requested, because a
province centroid can fall in empty countryside far from where people live.

Outputs:
    data/raw/geo/provinces.geojson   plate, name, nuts1, area_km2, centre_lat, centre_lon
    data/raw/geo/districts.geojson   plate, district, area_km2
"""

import io
import json
import logging

import geopandas as gpd
import pandas as pd

from pipeline import http
from pipeline.config import RAW
from pipeline.provinces import BY_PLATE, plate_for

log = logging.getLogger(__name__)

GEOBOUNDARIES_API = "https://www.geoboundaries.org/api/current/gbOpen/TUR/{level}/"
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"
OUT_DIR = RAW / "geo"

# Lambert azimuthal equal-area centred on Turkey, for areas in km².
EQUAL_AREA_CRS = "+proj=laea +lat_0=39 +lon_0=35 +datum=WGS84 +units=m"

CAPITALS_QUERY = """
SELECT ?iso ?capitalLabel ?coord WHERE {
  ?province wdt:P31 wd:Q48336; wdt:P300 ?iso.
  FILTER(STRSTARTS(?iso, "TR-"))
  ?province wdt:P36 ?capital.
  ?capital wdt:P625 ?coord.
  SERVICE wikibase:label { bd:serviceParam wikibase:language "tr". }
}
"""


def _boundaries(level: str) -> gpd.GeoDataFrame:
    meta = http.get_json(GEOBOUNDARIES_API.format(level=level))
    body = http.get(meta["simplifiedGeometryGeoJSON"])
    frame = gpd.read_file(io.BytesIO(body))
    return frame.to_crs(4326)


def _area_km2(frame: gpd.GeoDataFrame) -> pd.Series:
    areas: pd.Series = frame.geometry.to_crs(EQUAL_AREA_CRS).area / 1e6
    return areas


def province_centres() -> pd.DataFrame:
    body = http.get(
        WIKIDATA_SPARQL,
        params={"query": CAPITALS_QUERY, "format": "json"},
    )
    rows = []
    for binding in json.loads(body)["results"]["bindings"]:
        lon, lat = binding["coord"]["value"].removeprefix("Point(").rstrip(")").split()
        rows.append(
            {
                "plate": int(binding["iso"]["value"].removeprefix("TR-")),
                "capital": binding["capitalLabel"]["value"],
                "centre_lat": round(float(lat), 4),
                "centre_lon": round(float(lon), 4),
            }
        )
    # A capital can carry more than one coordinate statement; keep the first.
    centres = pd.DataFrame(rows).drop_duplicates("plate").sort_values("plate")
    if len(centres) != len(BY_PLATE):
        raise RuntimeError(f"expected 81 provincial capitals, got {len(centres)}")
    return centres


def build_provinces() -> gpd.GeoDataFrame:
    frame = _boundaries("ADM1")
    frame["plate"] = frame["shapeName"].map(plate_for)
    frame = frame.dissolve(by="plate", as_index=False)
    frame["name"] = frame["plate"].map(lambda plate: BY_PLATE[plate].name)
    frame["nuts1"] = frame["plate"].map(lambda plate: BY_PLATE[plate].nuts1)
    frame["area_km2"] = _area_km2(frame).round(1)
    frame = frame.merge(province_centres(), on="plate", how="left")
    columns = ["plate", "name", "nuts1", "capital", "area_km2", "centre_lat", "centre_lon"]
    return frame[[*columns, "geometry"]].sort_values("plate").reset_index(drop=True)


def build_districts(provinces: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    frame = _boundaries("ADM2")
    points = frame.copy()
    points["geometry"] = frame.geometry.to_crs(EQUAL_AREA_CRS).representative_point()
    points = points.to_crs(4326)
    joined = gpd.sjoin(points, provinces[["plate", "geometry"]], how="left", predicate="within")
    frame["plate"] = joined["plate"].to_numpy()
    unmatched = frame["plate"].isna().sum()
    if unmatched:
        log.warning("districts: %d polygons fall outside every province", unmatched)
    frame = frame.dropna(subset=["plate"]).astype({"plate": int})
    frame = frame.rename(columns={"shapeName": "district"})
    frame["area_km2"] = _area_km2(frame).round(1)
    columns = ["plate", "district", "area_km2", "geometry"]
    return frame[columns].sort_values(["plate", "district"]).reset_index(drop=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    provinces = build_provinces()
    provinces.to_file(OUT_DIR / "provinces.geojson", driver="GeoJSON")
    districts = build_districts(provinces)
    districts.to_file(OUT_DIR / "districts.geojson", driver="GeoJSON")
    log.info("boundaries: %d provinces, %d districts", len(provinces), len(districts))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
