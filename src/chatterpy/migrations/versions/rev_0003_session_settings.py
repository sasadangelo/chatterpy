# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Settings of each session: provider, model, temperature, system message and RAG.

The existing sessions get no value: a migration does not read the configuration, whose defaults they follow.

Revision ID: 0003
Revises: 0002
Create Date: 2027-01-01

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = ("provider", "model", "temperature", "system_message", "rag_enabled")
ALL_OR_NONE = (
    "(provider IS NULL AND model IS NULL AND temperature IS NULL AND system_message IS NULL AND rag_enabled IS NULL) "
    "OR (provider IS NOT NULL AND model IS NOT NULL AND system_message IS NOT NULL AND rag_enabled IS NOT NULL)"
)


def upgrade() -> None:
    with op.batch_alter_table("sessions") as batch:
        batch.add_column(sa.Column("provider", sa.String(32), nullable=True))
        batch.add_column(sa.Column("model", sa.String(128), nullable=True))
        batch.add_column(sa.Column("temperature", sa.Float(), nullable=True))
        batch.add_column(sa.Column("system_message", sa.Text(), nullable=True))
        batch.add_column(sa.Column("rag_enabled", sa.Boolean(), nullable=True))
        batch.create_check_constraint("ck_sessions_settings", ALL_OR_NONE)


def downgrade() -> None:
    with op.batch_alter_table("sessions") as batch:
        batch.drop_constraint("ck_sessions_settings", type_="check")
        for column in COLUMNS:
            batch.drop_column(column)
