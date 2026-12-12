# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The migrations create the schema of docs/db-design.md and match the tables declared in the adapters."""

from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect, text

from chatterpy import migrations
from chatterpy.core.database import create_database_engine


def upgraded(tmp_path: Path) -> Engine:
    engine = create_database_engine(f"sqlite:///{tmp_path / 'chatterpy.db'}")
    migrations.upgrade(engine)
    return engine


def test_an_empty_database_gets_every_table(tmp_path: Path) -> None:
    engine = upgraded(tmp_path)

    assert set(inspect(engine).get_table_names()) == {
        "alembic_version",
        "sessions",
        "messages",
        "knowledge_spaces",
        "sources",
    }


def test_upgrading_twice_changes_nothing(tmp_path: Path) -> None:
    engine = upgraded(tmp_path)

    migrations.upgrade(engine)

    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0001"


def test_the_migrations_match_the_tables_of_the_adapters(tmp_path: Path) -> None:
    engine = upgraded(tmp_path)

    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        differences = compare_metadata(context, migrations.TARGET_METADATA)  # type: ignore[arg-type]

    assert differences == []


def test_connections_enforce_foreign_keys_and_use_wal(tmp_path: Path) -> None:
    engine = upgraded(tmp_path)

    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert connection.execute(text("PRAGMA journal_mode")).scalar() == "wal"
