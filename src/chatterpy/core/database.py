# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""
SQLAlchemy building blocks shared by the repository adapters of every context: the engine and a UTC timestamp type.

Each context declares its own tables in its adapters; nothing here knows them.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Connection, DateTime, Engine, create_engine, event
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.pool import ConnectionPoolEntry
from sqlalchemy.types import TypeDecorator


def create_database_engine(url: str, echo: bool = False) -> Engine:
    """
    The engine of a database URL. On SQLite every connection enforces foreign keys and uses WAL, so the chat and
    DataWaeve can use the same file at the same time.

    Args:
        url: A SQLAlchemy URL, e.g. ``sqlite:////home/me/.chatterpy/chatterpy.db``
        echo: Log every SQL statement
    """
    engine: Engine = create_engine(url, echo=echo)
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", _configure_sqlite_connection)
    return engine


def _configure_sqlite_connection(dbapi_connection: DBAPIConnection, _record: ConnectionPoolEntry) -> None:
    """SQLite leaves foreign keys off and uses a rollback journal unless told otherwise, on each connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.execute("PRAGMA journal_mode = WAL")
    cursor.close()


@contextmanager
def schema_change(engine: Engine) -> Iterator[Connection]:
    """
    A transaction for changing the schema, in which SQLite does not enforce foreign keys.

    SQLite changes a table by copying it and dropping the old one: with foreign keys on, dropping it would also delete
    the rows of the other tables that refer to it (the messages of every session).
    """
    with engine.connect() as connection:
        sqlite: bool = engine.dialect.name == "sqlite"
        if sqlite:
            _set_foreign_keys(connection, enabled=False)
        try:
            with connection.begin():
                yield connection
        finally:
            if sqlite:
                _set_foreign_keys(connection, enabled=True)


def _set_foreign_keys(connection: Connection, enabled: bool) -> None:
    """SQLite ignores this setting inside a transaction, so it is changed in one of its own, with no other statement."""
    connection.exec_driver_sql(f"PRAGMA foreign_keys = {'ON' if enabled else 'OFF'}")
    connection.commit()


class UtcDateTime(TypeDecorator[datetime]):
    """
    A timezone-aware UTC datetime in Python, stored as a UTC timestamp without zone.

    SQLite has no time zones and gives back naive datetimes; the domain works with aware ones.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Naive datetime: pass a timezone-aware UTC datetime")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        return value.replace(tzinfo=UTC) if value is not None else None
