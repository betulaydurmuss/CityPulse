"""Alembic environment: the database URL comes from the app settings, the
schema from ``api.tables``."""

from alembic import context
from sqlalchemy import create_engine

from api.settings import get_settings
from api.tables import metadata


def include_object(obj: object, name: str | None, type_: str, *_: object) -> bool:
    # The PostGIS image ships its own tables (spatial_ref_sys, the TIGER
    # geocoder); only the tables defined in api.tables belong to this app.
    return type_ != "table" or name in metadata.tables


def run_migrations_offline() -> None:
    context.configure(
        url=get_settings().database_url,
        target_metadata=metadata,
        literal_binds=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(get_settings().database_url)
    with engine.connect() as connection:
        context.configure(
            connection=connection, target_metadata=metadata, include_object=include_object
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
