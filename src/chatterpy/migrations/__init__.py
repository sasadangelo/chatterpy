# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""
The database schema's Alembic migrations, run by the composition root at start.

To write a new one after changing the tables of a context's adapters::

    uv run alembic revision --autogenerate -m "what changed"
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, MetaData

from chatterpy.conversation.adapters.sqlalchemy_models import ConversationBase
from chatterpy.core.database import schema_change
from chatterpy.knowledge.adapters.sqlalchemy_models import KnowledgeBase

# The tables of every context that shares the database
TARGET_METADATA: list[MetaData] = [ConversationBase.metadata, KnowledgeBase.metadata]

MIGRATIONS_DIR: Path = Path(__file__).resolve().parent


def alembic_config() -> Config:
    """The Alembic configuration of these migrations, without an ini file."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    return config


def upgrade(engine: Engine) -> None:
    """Bring a database to the latest schema; an empty database gets every table."""
    config: Config = alembic_config()
    with schema_change(engine) as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
