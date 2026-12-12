# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""
Alembic's environment: which tables the migrations compare with, and how they reach the database.

At start, the composition root hands over its own connection. From the command line (``uv run alembic ...``) the URL
is the one of the configuration file, as for the chat.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

from chatterpy.core.database import create_database_engine
from chatterpy.migrations import TARGET_METADATA


def database_url() -> str:
    """The URL of alembic.ini if set, otherwise the one of the application settings."""
    url: str | None = context.config.get_main_option("sqlalchemy.url")
    if url:
        return url
    from chatterpy import bootstrap  # the command line only: the application passes its connection

    return bootstrap.database_url(bootstrap.load_app_settings())


def run(connection: Connection) -> None:
    # batch mode: SQLite changes a table by copying it, since its ALTER TABLE is limited
    context.configure(connection=connection, target_metadata=TARGET_METADATA, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


# alembic.ini sets up logging on the command line; the application keeps its own
if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name)

if context.is_offline_mode():
    context.configure(url=database_url(), target_metadata=TARGET_METADATA, literal_binds=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
elif (connection := context.config.attributes.get("connection")) is not None:
    run(connection)
else:
    with create_database_engine(database_url()).connect() as own_connection:
        run(own_connection)
        own_connection.commit()
