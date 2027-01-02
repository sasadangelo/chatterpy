# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Decoding parameters of each session: max tokens, top-k, top-p, repeat penalty and context size.

The existing sessions get no value. In one without stored settings they follow the configuration, like the others; in
one with stored settings, no value means the provider's default.

Revision ID: 0004
Revises: 0003
Create Date: 2027-01-02

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = ("max_tokens", "top_k", "top_p", "repeat_penalty", "context_size")
ALL_SET = "provider IS NOT NULL AND model IS NOT NULL AND system_message IS NOT NULL AND rag_enabled IS NOT NULL"
NONE_SET_BEFORE = (
    "provider IS NULL AND model IS NULL AND temperature IS NULL AND system_message IS NULL AND rag_enabled IS NULL"
)
NONE_SET = " AND ".join([NONE_SET_BEFORE, *(f"{column} IS NULL" for column in COLUMNS)])


def upgrade() -> None:
    with op.batch_alter_table("sessions") as batch:
        batch.drop_constraint("ck_sessions_settings", type_="check")
        batch.add_column(sa.Column("max_tokens", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("top_k", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("top_p", sa.Float(), nullable=True))
        batch.add_column(sa.Column("repeat_penalty", sa.Float(), nullable=True))
        batch.add_column(sa.Column("context_size", sa.Integer(), nullable=True))
        batch.create_check_constraint("ck_sessions_settings", f"({NONE_SET}) OR ({ALL_SET})")


def downgrade() -> None:
    with op.batch_alter_table("sessions") as batch:
        batch.drop_constraint("ck_sessions_settings", type_="check")
        for column in COLUMNS:
            batch.drop_column(column)
        batch.create_check_constraint("ck_sessions_settings", f"({NONE_SET_BEFORE}) OR ({ALL_SET})")
