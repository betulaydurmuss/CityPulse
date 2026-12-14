"""Create the CityPulse schema

Revision ID: 8c292e7865cd
Revises:
"""

from collections.abc import Sequence

import geoalchemy2
import sqlalchemy as sa
from alembic import op

revision: str = "8c292e7865cd"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.create_table(
        "air_quality_daily",
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("source", sa.String(length=8), nullable=False),
        sa.Column("pm10", sa.Float(), nullable=True),
        sa.Column("pm2_5", sa.Float(), nullable=True),
        sa.Column("nitrogen_dioxide", sa.Float(), nullable=True),
        sa.Column("ozone", sa.Float(), nullable=True),
        sa.Column("sulphur_dioxide", sa.Float(), nullable=True),
        sa.Column("carbon_monoxide", sa.Float(), nullable=True),
        sa.Column("dust", sa.Float(), nullable=True),
        sa.Column("european_aqi", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("plate", "date", "source"),
    )
    op.create_table(
        "air_quality_hourly",
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pm10", sa.Float(), nullable=True),
        sa.Column("pm2_5", sa.Float(), nullable=True),
        sa.Column("nitrogen_dioxide", sa.Float(), nullable=True),
        sa.Column("ozone", sa.Float(), nullable=True),
        sa.Column("sulphur_dioxide", sa.Float(), nullable=True),
        sa.Column("carbon_monoxide", sa.Float(), nullable=True),
        sa.Column("dust", sa.Float(), nullable=True),
        sa.Column("european_aqi", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("plate", "time"),
    )
    op.create_table(
        "anomalies",
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("method", sa.String(length=20), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("cause", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("plate", "date", "method"),
    )
    op.create_table(
        "cities",
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("name", sa.String(length=40), nullable=False),
        sa.Column("nuts1", sa.String(length=4), nullable=False),
        sa.Column("is_pilot", sa.Boolean(), nullable=False),
        sa.Column("population", sa.Integer(), nullable=True),
        sa.Column("population_year", sa.SmallInteger(), nullable=True),
        sa.Column("area_km2", sa.Float(), nullable=True),
        sa.Column("density", sa.Float(), nullable=True),
        sa.Column(
            "centre",
            geoalchemy2.types.Geometry(
                geometry_type="POINT",
                srid=4326,
                dimension=2,
                from_text="ST_GeomFromEWKT",
                name="geometry",
            ),
            nullable=True,
        ),
        sa.Column(
            "geom",
            geoalchemy2.types.Geometry(
                geometry_type="MULTIPOLYGON",
                srid=4326,
                dimension=2,
                from_text="ST_GeomFromEWKT",
                name="geometry",
            ),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("plate"),
    )
    op.create_table(
        "city_indicators",
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("indicator", sa.String(length=40), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("year", sa.SmallInteger(), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.PrimaryKeyConstraint("plate", "indicator"),
    )
    op.create_table(
        "city_reports",
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("lang", sa.String(length=2), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True
        ),
        sa.Column("body", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("plate", "lang"),
    )
    op.create_table(
        "city_texts",
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("lang", sa.String(length=2), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("extract", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("licence", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("plate", "lang"),
    )
    op.create_table(
        "districts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("area_km2", sa.Float(), nullable=True),
        sa.Column(
            "geom",
            geoalchemy2.types.Geometry(
                geometry_type="MULTIPOLYGON",
                srid=4326,
                dimension=2,
                from_text="ST_GeomFromEWKT",
                name="geometry",
            ),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_districts_plate"), "districts", ["plate"], unique=False)
    op.create_table(
        "forecasts",
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("target", sa.String(length=16), nullable=False),
        sa.Column("origin_date", sa.Date(), nullable=False),
        sa.Column("horizon", sa.SmallInteger(), nullable=False),
        sa.Column("model", sa.String(length=20), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("low", sa.Float(), nullable=True),
        sa.Column("high", sa.Float(), nullable=True),
        sa.Column("kind", sa.String(length=8), nullable=False),
        sa.PrimaryKeyConstraint("plate", "target", "origin_date", "horizon", "model"),
    )
    op.create_index(
        "ix_forecasts_lookup", "forecasts", ["plate", "target", "kind", "origin_date"], unique=False
    )
    op.create_table(
        "green_areas",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("osm_type", sa.String(length=8), nullable=False),
        sa.Column("osm_id", sa.BigInteger(), nullable=False),
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("district", sa.String(length=60), nullable=True),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("area_m2", sa.Float(), nullable=True),
        sa.Column(
            "geom",
            geoalchemy2.types.Geometry(
                geometry_type="MULTIPOLYGON",
                srid=4326,
                dimension=2,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_green_areas_plate"), "green_areas", ["plate"], unique=False)
    op.create_table(
        "model_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("task", sa.String(length=20), nullable=False),
        sa.Column("trained_on", sa.Date(), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("card", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_model_runs_task"), "model_runs", ["task"], unique=False)
    op.create_table(
        "pois",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("osm_type", sa.String(length=8), nullable=False),
        sa.Column("osm_id", sa.BigInteger(), nullable=False),
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("district", sa.String(length=60), nullable=True),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("name_en", sa.Text(), nullable=True),
        sa.Column("wikidata", sa.String(length=20), nullable=True),
        sa.Column(
            "geom",
            geoalchemy2.types.Geometry(
                geometry_type="POINT",
                srid=4326,
                dimension=2,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pois_plate_category", "pois", ["plate", "category"], unique=False)
    op.create_table(
        "traffic_hourly",
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("avg_speed_kmh", sa.Float(), nullable=True),
        sa.Column("vehicles", sa.Float(), nullable=True),
        sa.Column("cells", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("plate", "time"),
    )
    op.create_table(
        "traffic_summary",
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("congestion_pct", sa.Float(), nullable=True),
        sa.Column("travel_time_10km_s", sa.Float(), nullable=True),
        sa.Column("rush_hour_speed_kmh", sa.Float(), nullable=True),
        sa.Column("distance_15min_km", sa.Float(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("retrieved", sa.Date(), nullable=True),
        sa.PrimaryKeyConstraint("plate"),
    )
    op.create_table(
        "weather_daily",
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("temperature_mean", sa.Float(), nullable=True),
        sa.Column("temperature_min", sa.Float(), nullable=True),
        sa.Column("temperature_max", sa.Float(), nullable=True),
        sa.Column("humidity_mean", sa.Float(), nullable=True),
        sa.Column("precipitation_sum", sa.Float(), nullable=True),
        sa.Column("wind_speed_mean", sa.Float(), nullable=True),
        sa.Column("wind_direction", sa.Float(), nullable=True),
        sa.Column("pressure_mean", sa.Float(), nullable=True),
        sa.Column("blh_mean", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("plate", "date"),
    )
    op.create_table(
        "clusters",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("cluster", sa.SmallInteger(), nullable=False),
        sa.Column("ward_cluster", sa.SmallInteger(), nullable=True),
        sa.Column("label_en", sa.Text(), nullable=True),
        sa.Column("label_tr", sa.Text(), nullable=True),
        sa.Column("pc1", sa.Float(), nullable=True),
        sa.Column("pc2", sa.Float(), nullable=True),
        sa.Column("distance", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["run_id"], ["model_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("run_id", "plate"),
    )
    op.create_table(
        "similar_provinces",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("plate", sa.SmallInteger(), nullable=False),
        sa.Column("rank", sa.SmallInteger(), nullable=False),
        sa.Column("similar_plate", sa.SmallInteger(), nullable=False),
        sa.Column("distance", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["model_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("run_id", "plate", "rank"),
    )

    # The newest clustering run, so queries need not repeat the subquery.
    op.execute(
        """
        CREATE VIEW latest_clusters AS
        SELECT c.* FROM clusters c
        WHERE c.run_id = (SELECT max(id) FROM model_runs WHERE task = 'clustering')
        """
    )


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS latest_clusters")
    op.drop_table("similar_provinces")
    op.drop_table("clusters")
    op.drop_table("weather_daily")
    op.drop_table("traffic_summary")
    op.drop_table("traffic_hourly")
    op.drop_index("ix_pois_plate_category", table_name="pois")
    op.drop_table("pois")
    op.drop_index(op.f("ix_model_runs_task"), table_name="model_runs")
    op.drop_table("model_runs")
    op.drop_index(op.f("ix_green_areas_plate"), table_name="green_areas")
    op.drop_table("green_areas")
    op.drop_index("ix_forecasts_lookup", table_name="forecasts")
    op.drop_table("forecasts")
    op.drop_index(op.f("ix_districts_plate"), table_name="districts")
    op.drop_table("districts")
    op.drop_table("city_texts")
    op.drop_table("city_reports")
    op.drop_table("city_indicators")
    op.drop_table("cities")
    op.drop_table("anomalies")
    op.drop_table("air_quality_hourly")
    op.drop_table("air_quality_daily")
