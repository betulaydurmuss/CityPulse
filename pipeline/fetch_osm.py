"""D6 — Points of interest and green areas from OpenStreetMap.

The public Overpass instances refuse or throttle bulk queries for a whole
country, so the extract for Turkey is downloaded once from Geofabrik and read
locally with pyosmium. The result is the same OpenStreetMap data, without
rate limits, and reproducible from the extract's date.

Every POI is reduced to one point (areas contribute their centroid) and
placed in a province and district. Parks and gardens are also kept as
polygons so green space can be measured in square metres.

Outputs:
    data/raw/osm/pois.parquet          category, name, lat, lon, plate, district
    data/raw/osm/green_areas.parquet   GeoParquet of park and garden polygons
"""

import logging
from collections.abc import Iterable
from dataclasses import dataclass

import geopandas as gpd
import osmium
import pandas as pd
from shapely import wkb

from pipeline import http
from pipeline.config import RAW

log = logging.getLogger(__name__)

EXTRACT_URL = "https://download.geofabrik.de/europe/turkey-latest.osm.pbf"
OUT_DIR = RAW / "osm"
EXTRACT = OUT_DIR / "turkey-latest.osm.pbf"

# Category order matters: a feature tagged as both takes the first match.
CATEGORIES: dict[str, tuple[tuple[str, str], ...]] = {
    "hospital": (("amenity", "hospital"),),
    "clinic": (("amenity", "clinic"), ("amenity", "doctors")),
    "pharmacy": (("amenity", "pharmacy"),),
    "university": (("amenity", "university"),),
    "school": (("amenity", "school"),),
    "kindergarten": (("amenity", "kindergarten"),),
    "library": (("amenity", "library"),),
    "museum": (("tourism", "museum"),),
    "theatre": (("amenity", "theatre"), ("amenity", "arts_centre")),
    "cinema": (("amenity", "cinema"),),
    "historic": tuple(
        ("historic", value)
        for value in (
            "castle",
            "monument",
            "ruins",
            "archaeological_site",
            "fort",
            "city_gate",
            "tomb",
        )
    ),
    "attraction": (("tourism", "attraction"), ("tourism", "viewpoint")),
    "restaurant": (("amenity", "restaurant"), ("amenity", "fast_food")),
    "cafe": (("amenity", "cafe"),),
    "hotel": (("tourism", "hotel"),),
    "worship": (("amenity", "place_of_worship"),),
    "park": (("leisure", "park"),),
    "bus_stop": (("highway", "bus_stop"),),
    "rail_station": (("railway", "station"), ("railway", "halt"), ("railway", "tram_stop")),
    "ferry_terminal": (("amenity", "ferry_terminal"),),
    "bicycle_rental": (("amenity", "bicycle_rental"),),
}

GREEN_TAGS: tuple[tuple[str, str], ...] = (
    ("leisure", "park"),
    ("leisure", "garden"),
    ("landuse", "recreation_ground"),
    ("landuse", "village_green"),
)

_ALL_TAGS = tuple({pair for pairs in CATEGORIES.values() for pair in pairs} | set(GREEN_TAGS))


@dataclass
class _Collected:
    pois: list[dict[str, object]]
    green: list[dict[str, object]]


def _category(tags: osmium.osm.TagList) -> str | None:
    for category, pairs in CATEGORIES.items():
        for key, value in pairs:
            if tags.get(key) == value:
                return category
    return None


def _green_kind(tags: osmium.osm.TagList) -> str | None:
    for key, value in GREEN_TAGS:
        if tags.get(key) == value:
            return value
    return None


def _collect(objects: Iterable[object]) -> _Collected:
    factory = osmium.geom.WKBFactory()
    collected = _Collected(pois=[], green=[])
    for obj in objects:
        if isinstance(obj, osmium.osm.Node):
            category = _category(obj.tags)
            if category is None or not obj.location.valid():
                continue
            osm_type, osm_id, tags = "node", obj.id, obj.tags
            lon, lat = obj.location.lon, obj.location.lat
            geometry = None
            green = None
        elif isinstance(obj, osmium.osm.Area):
            category = _category(obj.tags)
            green = _green_kind(obj.tags)
            if category is None and green is None:
                continue
            try:
                geometry = wkb.loads(bytes.fromhex(factory.create_multipolygon(obj)))
            except RuntimeError:
                continue
            centre = geometry.representative_point()
            lon, lat = centre.x, centre.y
            osm_type = "way" if obj.from_way() else "relation"
            osm_id, tags = obj.orig_id(), obj.tags
        else:
            continue

        name = tags.get("name")
        if category is not None:
            collected.pois.append(
                {
                    "osm_type": osm_type,
                    "osm_id": osm_id,
                    "category": category,
                    "name": name,
                    "name_en": tags.get("name:en"),
                    "wikidata": tags.get("wikidata"),
                    "lat": lat,
                    "lon": lon,
                }
            )
        if green is not None and geometry is not None:
            collected.green.append(
                {"osm_type": osm_type, "osm_id": osm_id, "kind": green, "name": name}
                | {"geometry": geometry}
            )
    return collected


def _read_extract() -> _Collected:
    tag_filter = osmium.filter.TagFilter(*_ALL_TAGS)
    processor = (
        osmium.FileProcessor(str(EXTRACT))
        .with_locations()
        .with_areas(tag_filter)
        .with_filter(tag_filter)
    )
    return _collect(processor)


def _locate(points: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Attach plate and district by point-in-polygon against the district map."""
    districts = gpd.read_file(RAW / "geo" / "districts.geojson")[["plate", "district", "geometry"]]
    joined = gpd.sjoin(points, districts, how="left", predicate="within")
    joined = joined[~joined.index.duplicated(keep="first")]
    return joined.drop(columns="index_right")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    http.download(EXTRACT_URL, EXTRACT)
    collected = _read_extract()
    log.info("osm: %d POIs, %d green polygons", len(collected.pois), len(collected.green))

    pois = pd.DataFrame(collected.pois)
    points = gpd.GeoDataFrame(pois, geometry=gpd.points_from_xy(pois.lon, pois.lat), crs=4326)
    located = _locate(points)
    outside = located["plate"].isna().sum()
    log.info("osm: %d POIs fall outside Turkey's districts and are dropped", outside)
    located = located.dropna(subset=["plate"]).astype({"plate": int})
    pd.DataFrame(located.drop(columns="geometry")).to_parquet(OUT_DIR / "pois.parquet")

    green = gpd.GeoDataFrame(collected.green, geometry="geometry", crs=4326)
    centroids = green.copy()
    centroids["geometry"] = green.geometry.representative_point()
    placed = _locate(centroids)
    green["plate"] = placed["plate"].to_numpy()
    green["district"] = placed["district"].to_numpy()
    green = green.dropna(subset=["plate"]).astype({"plate": int})
    green.to_parquet(OUT_DIR / "green_areas.parquet")
    log.info("osm: wrote %d POIs and %d green areas", len(located), len(green))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
