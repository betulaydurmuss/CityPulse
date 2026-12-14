"""Database schema (PostgreSQL 16 + PostGIS), shared by the API, the loader
and the Alembic migrations.

Geometries are stored in WGS 84 (EPSG:4326), the system the web map uses.
Places, parks and hourly series are loaded for the six pilot cities; the
81-province tables carry the aggregated indicators used for clustering and
comparison. İstanbul's traffic is kept as one city-wide series per hour: the
40 million cell-hours stay in Parquet, where the notebooks read them.
"""

from geoalchemy2 import Geometry
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    SmallInteger,
    String,
    Table,
    Text,
    func,
)

metadata = MetaData()

POLLUTANTS = (
    "pm10",
    "pm2_5",
    "nitrogen_dioxide",
    "ozone",
    "sulphur_dioxide",
    "carbon_monoxide",
)

cities = Table(
    "cities",
    metadata,
    Column("plate", SmallInteger, primary_key=True),
    Column("name", String(40), nullable=False),
    Column("nuts1", String(4), nullable=False),
    Column("is_pilot", Boolean, nullable=False),
    Column("population", Integer),
    Column("population_year", SmallInteger),
    Column("area_km2", Float),
    Column("density", Float),
    Column("centre", Geometry("POINT", srid=4326)),
    Column("geom", Geometry("MULTIPOLYGON", srid=4326)),
)

city_texts = Table(
    "city_texts",
    metadata,
    Column("plate", SmallInteger, primary_key=True),
    Column("lang", String(2), primary_key=True),
    Column("title", Text, nullable=False),
    Column("extract", Text, nullable=False),
    Column("url", Text, nullable=False),
    Column("licence", Text, nullable=False),
)

districts = Table(
    "districts",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("plate", SmallInteger, nullable=False, index=True),
    Column("name", String(60), nullable=False),
    Column("area_km2", Float),
    Column("geom", Geometry("MULTIPOLYGON", srid=4326)),
)

pois = Table(
    "pois",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("osm_type", String(8), nullable=False),
    Column("osm_id", BigInteger, nullable=False),
    Column("plate", SmallInteger, nullable=False),
    Column("district", String(60)),
    Column("category", String(20), nullable=False),
    Column("name", Text),
    Column("name_en", Text),
    Column("wikidata", String(20)),
    Column("geom", Geometry("POINT", srid=4326), nullable=False),
    Index("ix_pois_plate_category", "plate", "category"),
)

green_areas = Table(
    "green_areas",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("osm_type", String(8), nullable=False),
    Column("osm_id", BigInteger, nullable=False),
    Column("plate", SmallInteger, nullable=False, index=True),
    Column("district", String(60)),
    Column("kind", String(20), nullable=False),
    Column("name", Text),
    Column("area_m2", Float),
    Column("geom", Geometry("MULTIPOLYGON", srid=4326), nullable=False),
)

city_indicators = Table(
    "city_indicators",
    metadata,
    Column("plate", SmallInteger, primary_key=True),
    Column("indicator", String(40), primary_key=True),
    Column("value", Float),
    Column("year", SmallInteger, nullable=False),
    Column("source", String(40), nullable=False),
)

air_quality_hourly = Table(
    "air_quality_hourly",
    metadata,
    Column("plate", SmallInteger, primary_key=True),
    Column("time", DateTime(timezone=True), primary_key=True),
    *(Column(name, Float) for name in POLLUTANTS),
    Column("dust", Float),
    Column("european_aqi", Float),
)

air_quality_daily = Table(
    "air_quality_daily",
    metadata,
    Column("plate", SmallInteger, primary_key=True),
    Column("date", Date, primary_key=True),
    Column("source", String(8), primary_key=True),  # "model" (CAMS) or "station"
    *(Column(name, Float) for name in POLLUTANTS),
    Column("dust", Float),
    Column("european_aqi", Float),
)

weather_daily = Table(
    "weather_daily",
    metadata,
    Column("plate", SmallInteger, primary_key=True),
    Column("date", Date, primary_key=True),
    Column("temperature_mean", Float),
    Column("temperature_min", Float),
    Column("temperature_max", Float),
    Column("humidity_mean", Float),
    Column("precipitation_sum", Float),
    Column("wind_speed_mean", Float),
    Column("wind_direction", Float),
    Column("pressure_mean", Float),
    Column("blh_mean", Float),
)

traffic_hourly = Table(
    "traffic_hourly",
    metadata,
    Column("plate", SmallInteger, primary_key=True),
    Column("time", DateTime(timezone=True), primary_key=True),
    Column("avg_speed_kmh", Float),
    Column("vehicles", Float),
    Column("cells", Integer),
)

traffic_summary = Table(
    "traffic_summary",
    metadata,
    Column("plate", SmallInteger, primary_key=True),
    Column("congestion_pct", Float),
    Column("travel_time_10km_s", Float),
    Column("rush_hour_speed_kmh", Float),
    Column("distance_15min_km", Float),
    Column("source_url", Text),
    Column("retrieved", Date),
)

model_runs = Table(
    "model_runs",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("task", String(20), nullable=False, index=True),
    Column("trained_on", Date, nullable=False),
    Column("summary", JSON, nullable=False),
    Column("card", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), server_default=func.now()),
)

clusters = Table(
    "clusters",
    metadata,
    Column("run_id", Integer, ForeignKey("model_runs.id", ondelete="CASCADE"), primary_key=True),
    Column("plate", SmallInteger, primary_key=True),
    Column("cluster", SmallInteger, nullable=False),
    Column("ward_cluster", SmallInteger),
    Column("label_en", Text),
    Column("label_tr", Text),
    Column("pc1", Float),
    Column("pc2", Float),
    Column("distance", Float),
)

similar_provinces = Table(
    "similar_provinces",
    metadata,
    Column("run_id", Integer, ForeignKey("model_runs.id", ondelete="CASCADE"), primary_key=True),
    Column("plate", SmallInteger, primary_key=True),
    Column("rank", SmallInteger, primary_key=True),
    Column("similar_plate", SmallInteger, nullable=False),
    Column("distance", Float, nullable=False),
)

anomalies = Table(
    "anomalies",
    metadata,
    Column("plate", SmallInteger, primary_key=True),
    Column("date", Date, primary_key=True),
    Column("method", String(20), primary_key=True),
    Column("score", Float),
    Column("cause", Text),
)

forecasts = Table(
    "forecasts",
    metadata,
    Column("plate", SmallInteger, primary_key=True),
    Column("target", String(16), primary_key=True),
    Column("origin_date", Date, primary_key=True),
    Column("horizon", SmallInteger, primary_key=True),
    Column("model", String(20), primary_key=True),
    Column("target_date", Date, nullable=False),
    Column("value", Float, nullable=False),
    Column("low", Float),
    Column("high", Float),
    Column("kind", String(8), nullable=False),  # "backtest" or "live"
    Index("ix_forecasts_lookup", "plate", "target", "kind", "origin_date"),
)

city_reports = Table(
    "city_reports",
    metadata,
    Column("plate", SmallInteger, primary_key=True),
    Column("lang", String(2), primary_key=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now()),
    Column("body", JSON, nullable=False),
)
