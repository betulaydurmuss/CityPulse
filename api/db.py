"""Database access for the API: one pooled engine, one connection per request.

Every query is a SQLAlchemy expression or a ``text()`` statement with bound
parameters; no SQL is built from request values.
"""

from collections.abc import Iterator, Mapping
from functools import lru_cache
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy import Connection, Engine, Executable, create_engine

from api.settings import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True, pool_size=5)


def get_connection() -> Iterator[Connection]:
    with get_engine().connect() as connection:
        yield connection


Db = Annotated[Connection, Depends(get_connection)]


def fetch_all(
    connection: Connection, statement: Executable, params: Mapping[str, Any] | None = None
) -> list[dict[str, Any]]:
    result = connection.execute(statement, dict(params or {}))
    return [dict(row) for row in result.mappings()]


def fetch_one(
    connection: Connection, statement: Executable, params: Mapping[str, Any] | None = None
) -> dict[str, Any] | None:
    row = connection.execute(statement, dict(params or {})).mappings().first()
    return dict(row) if row is not None else None
