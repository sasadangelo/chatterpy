# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Initial schema: sessions, messages, knowledge spaces and sources (docs/db-design.md 0.1, sql/schema.sql).

Revision ID: 0001
Revises:
Create Date: 2026-12-12

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=False),
    ]


def upgrade() -> None:
    # Conversation context
    op.create_table(
        "sessions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("public_id", sa.String(36), nullable=False),
        sa.Column("name", sa.String(43), server_default="Nuova chat", nullable=False),
        sa.Column("knowledge_space_id", sa.String(36), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("public_id", name="uq_sessions_public_id"),
        sa.UniqueConstraint("knowledge_space_id", name="uq_sessions_knowledge_space_id"),
        sa.CheckConstraint("length(name) BETWEEN 1 AND 43", name="ck_sessions_name_length"),
    )
    op.create_table(
        "messages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("metadata_json", sa.Text(), server_default="{}", nullable=False),
        *_timestamps(),
        sa.CheckConstraint("role IN ('user', 'assistant')", name="ck_messages_role"),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
            name="fk_messages_session_id",
            ondelete="CASCADE",
            onupdate="CASCADE",
        ),
    )
    op.create_index("idx_messages_session_id", "messages", ["session_id", "id"])

    # Knowledge context
    op.create_table(
        "knowledge_spaces",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("public_id", sa.String(36), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("vector_collection_name", sa.String(64), nullable=False),
        sa.Column("embedding_provider", sa.String(32), nullable=False),
        sa.Column("embedding_model", sa.String(128), nullable=False),
        sa.Column("vector_size", sa.Integer(), nullable=False),
        sa.Column("distance_function", sa.String(16), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("public_id", name="uq_knowledge_spaces_public_id"),
        sa.UniqueConstraint("vector_collection_name", name="uq_knowledge_spaces_vector_collection_name"),
        sa.CheckConstraint("vector_size > 0", name="ck_knowledge_spaces_vector_size"),
        sa.CheckConstraint(
            "distance_function IN ('Cosine', 'Euclid', 'Dot')", name="ck_knowledge_spaces_distance_function"
        ),
    )
    op.create_table(
        "sources",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("public_id", sa.String(36), nullable=False),
        sa.Column("knowledge_space_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("location", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.CHAR(64), nullable=False),
        sa.Column("status", sa.String(16), server_default="pending", nullable=False),
        sa.Column("chunk_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("public_id", name="uq_sources_public_id"),
        sa.CheckConstraint("kind IN ('pdf', 'wikipedia')", name="ck_sources_kind"),
        sa.CheckConstraint("status IN ('pending', 'ready', 'failed')", name="ck_sources_status"),
        sa.CheckConstraint("chunk_count >= 0", name="ck_sources_chunk_count"),
        sa.CheckConstraint("error IS NULL OR status = 'failed'", name="ck_sources_error"),
        sa.ForeignKeyConstraint(
            ["knowledge_space_id"],
            ["knowledge_spaces.id"],
            name="fk_sources_knowledge_space_id",
            ondelete="CASCADE",
            onupdate="CASCADE",
        ),
    )
    op.create_index("idx_sources_knowledge_space_id", "sources", ["knowledge_space_id", "created_at"])
    op.create_index(
        "uq_sources_knowledge_space_id_content_hash",
        "sources",
        ["knowledge_space_id", "content_hash"],
        unique=True,
        sqlite_where=sa.text("status <> 'failed'"),
        postgresql_where=sa.text("status <> 'failed'"),
    )


def downgrade() -> None:
    op.drop_table("sources")
    op.drop_table("knowledge_spaces")
    op.drop_table("messages")
    op.drop_table("sessions")
