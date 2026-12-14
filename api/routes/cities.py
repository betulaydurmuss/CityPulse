"""Cities, boundaries, districts and places."""

import json
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text

from api.db import Db, fetch_all, fetch_one
from api.params import Plate, PoiCategory, bbox, pilot

router = APIRouter(prefix="/api", tags=["cities"])

# About 200 m at Turkey's latitude: enough for a country or city map.
SIMPLIFY_DEGREES = 0.002
MAX_POIS = 5_000


class City(BaseModel):
    plate: int
    name: str
    nuts1: str
    is_pilot: bool
    population: int | None
    population_year: int | None
    area_km2: float | None
    density: float | None
    lat: float
    lon: float
    cluster: int | None
    cluster_label_en: str | None
    cluster_label_tr: str | None


class CityText(BaseModel):
    title: str
    extract: str
    url: str
    licence: str


class Indicator(BaseModel):
    indicator: str
    value: float | None
    year: int
    source: str
    rank: int
    of: int


class SimilarCity(BaseModel):
    plate: int
    name: str
    distance: float


class TrafficSummary(BaseModel):
    congestion_pct: float | None
    travel_time_10km_s: float | None
    rush_hour_speed_kmh: float | None
    distance_15min_km: float | None
    source_url: str | None
    retrieved: str | None


class CityDetail(City):
    text: CityText | None
    indicators: list[Indicator]
    similar: list[SimilarCity]
    traffic: TrafficSummary | None


CITY_QUERY = """
    SELECT ci.plate, ci.name, ci.nuts1, ci.is_pilot, ci.population, ci.population_year,
           ci.area_km2, ci.density, ST_Y(ci.centre) AS lat, ST_X(ci.centre) AS lon,
           cl.cluster, cl.label_en AS cluster_label_en, cl.label_tr AS cluster_label_tr
    FROM cities ci LEFT JOIN latest_clusters cl USING (plate)
    WHERE (CAST(:plate AS int) IS NULL OR ci.plate = :plate)
      AND (NOT CAST(:pilot_only AS boolean) OR ci.is_pilot)
    ORDER BY ci.plate
"""


@router.get("/cities", response_model=list[City])
def list_cities(
    db: Db, pilot_only: Annotated[bool, Query(alias="pilot")] = False
) -> list[dict[str, Any]]:
    """All 81 provinces, or only the six pilot cities."""
    return fetch_all(db, text(CITY_QUERY), {"plate": None, "pilot_only": pilot_only})


@router.get("/cities/{plate}", response_model=CityDetail)
def city(
    plate: Plate, db: Db, lang: Annotated[str, Query(pattern="^(tr|en)$")] = "tr"
) -> dict[str, Any]:
    """One province: profile, introduction, indicators with their national rank,
    the most similar provinces and, where available, the traffic summary."""
    row = fetch_one(db, text(CITY_QUERY), {"plate": plate, "pilot_only": False})
    if row is None:
        raise HTTPException(404, "unknown province")
    row["text"] = fetch_one(
        db,
        text("SELECT title, extract, url, licence FROM city_texts WHERE plate = :p AND lang = :l"),
        {"p": plate, "l": lang},
    )
    row["indicators"] = fetch_all(
        db,
        text(
            """
            SELECT indicator, value, year, source, rank, of FROM (
                SELECT plate, indicator, value, year, source,
                       rank() OVER (PARTITION BY indicator ORDER BY value DESC NULLS LAST) AS rank,
                       count(*) OVER (PARTITION BY indicator) AS of
                FROM city_indicators
            ) ranked WHERE plate = :plate ORDER BY indicator
            """
        ),
        {"plate": plate},
    )
    row["similar"] = fetch_all(
        db,
        text(
            """
            SELECT s.similar_plate AS plate, c.name, s.distance
            FROM similar_provinces s JOIN cities c ON c.plate = s.similar_plate
            WHERE s.plate = :plate
              AND s.run_id = (SELECT max(id) FROM model_runs WHERE task = 'clustering')
            ORDER BY s.rank
            """
        ),
        {"plate": plate},
    )
    traffic = fetch_one(
        db,
        text(
            "SELECT congestion_pct, travel_time_10km_s, rush_hour_speed_kmh, distance_15min_km,"
            " source_url, retrieved::text AS retrieved FROM traffic_summary WHERE plate = :plate"
        ),
        {"plate": plate},
    )
    row["traffic"] = traffic
    return row


def _features(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": json.loads(row.pop("geometry")),
                "properties": row,
            }
            for row in rows
        ],
    }


@router.get("/map/provinces")
def provinces_geojson(db: Db) -> dict[str, Any]:
    """The 81 provinces as simplified GeoJSON with their cluster, for the
    national map."""
    rows = fetch_all(
        db,
        text(
            """
            SELECT ci.plate, ci.name, ci.is_pilot, cl.cluster,
                   cl.label_en AS cluster_label_en, cl.label_tr AS cluster_label_tr,
                   ST_AsGeoJSON(ST_SimplifyPreserveTopology(ci.geom, :tol), 4) AS geometry
            FROM cities ci LEFT JOIN latest_clusters cl USING (plate) ORDER BY ci.plate
            """
        ),
        {"tol": SIMPLIFY_DEGREES},
    )
    return _features(rows)


@router.get("/cities/{plate}/districts")
def districts_geojson(plate: Plate, db: Db) -> dict[str, Any]:
    """District boundaries of a pilot city with their place and park counts."""
    pilot(plate)
    rows = fetch_all(
        db,
        text(
            """
            SELECT d.name, d.area_km2,
                   (SELECT count(*) FROM pois p
                    WHERE p.plate = d.plate AND p.district = d.name) AS pois,
                   (SELECT coalesce(sum(g.area_m2), 0) FROM green_areas g
                    WHERE g.plate = d.plate AND g.district = d.name) AS green_m2,
                   ST_AsGeoJSON(ST_SimplifyPreserveTopology(d.geom, :tol), 5) AS geometry
            FROM districts d WHERE d.plate = :plate ORDER BY d.name
            """
        ),
        {"plate": plate, "tol": SIMPLIFY_DEGREES / 4},
    )
    return _features(rows)


@router.get("/cities/{plate}/pois")
def pois_geojson(
    plate: Plate,
    db: Db,
    category: Annotated[list[PoiCategory] | None, Query()] = None,
    bbox_text: Annotated[
        str | None, Query(alias="bbox", description="min_lon,min_lat,max_lon,max_lat")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_POIS)] = 2_000,
) -> dict[str, Any]:
    """Places in a pilot city, optionally filtered by category and map extent.
    Named places come first."""
    pilot(plate)
    box = bbox(bbox_text)
    rows = fetch_all(
        db,
        text(
            """
            SELECT id, category, name, name_en, district, wikidata,
                   ST_AsGeoJSON(geom, 6) AS geometry
            FROM pois
            WHERE plate = :plate
              AND (CAST(:categories AS text[]) IS NULL OR category = ANY(:categories))
              AND (CAST(:min_lon AS float) IS NULL
                   OR geom && ST_MakeEnvelope(:min_lon, :min_lat, :max_lon, :max_lat, 4326))
            ORDER BY name IS NULL, id
            LIMIT :limit
            """
        ),
        {
            "plate": plate,
            "categories": list(category) if category else None,
            "min_lon": box[0] if box else None,
            "min_lat": box[1] if box else None,
            "max_lon": box[2] if box else None,
            "max_lat": box[3] if box else None,
            "limit": limit,
        },
    )
    return _features(rows)


class CategoryCount(BaseModel):
    category: str
    count: int
    per_100k: float | None


@router.get("/cities/{plate}/pois/summary", response_model=list[CategoryCount])
def poi_summary(plate: Plate, db: Db) -> list[dict[str, Any]]:
    """Number of places per category, and per 100,000 residents."""
    pilot(plate)
    return fetch_all(
        db,
        text(
            """
            SELECT p.category, count(*) AS count,
                   round((count(*) * 1e5 / nullif(c.population, 0))::numeric, 2)::float AS per_100k
            FROM pois p JOIN cities c USING (plate)
            WHERE p.plate = :plate GROUP BY p.category, c.population ORDER BY count DESC
            """
        ),
        {"plate": plate},
    )
