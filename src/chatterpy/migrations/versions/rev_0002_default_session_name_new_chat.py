# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The default session name becomes "New chat", also for the sessions that still have the old one.

Revision ID: 0002
Revises: 0001
Create Date: 2027-01-01

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_NAME = "Nuova chat"
NEW_NAME = "New chat"


def upgrade() -> None:
    _change_default_name(old=OLD_NAME, new=NEW_NAME)


def downgrade() -> None:
    _change_default_name(old=NEW_NAME, new=OLD_NAME)


def _change_default_name(old: str, new: str) -> None:
    sessions = sa.table("sessions", sa.column("name", sa.String))
    op.execute(sessions.update().where(sessions.c.name == old).values(name=new))
    # SQLite copies the table and drops the old one: the migrations run with foreign keys off, or the messages would go
    with op.batch_alter_table("sessions") as batch:
        batch.alter_column("name", existing_type=sa.String(43), existing_nullable=False, server_default=new)
