# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""
The Knowledge context's tables: knowledge_spaces and sources (see docs/db-design.md).

The context has its own declarative base, so its tables cannot reference another context's. Only the repository
adapters of this package use these data-access objects.
"""

from datetime import UTC, datetime

from sqlalchemy import CHAR, CheckConstraint, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from chatterpy.core.database import UtcDateTime


def _now() -> datetime:
    return datetime.now(UTC)


class KnowledgeBase(DeclarativeBase):
    """Declarative base of the Knowledge context's tables."""


class KnowledgeSpaceDAO(KnowledgeBase):
    """A row of ``knowledge_spaces``: the documents of one session."""

    __tablename__ = "knowledge_spaces"
    __table_args__ = (
        CheckConstraint("vector_size > 0", name="ck_knowledge_spaces_vector_size"),
        CheckConstraint(
            "distance_function IN ('Cosine', 'Euclid', 'Dot')", name="ck_knowledge_spaces_distance_function"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(36), unique=True)  # equal to its session's public_id
    name: Mapped[str] = mapped_column(String(100))
    vector_collection_name: Mapped[str] = mapped_column(String(64), unique=True)

    # --- Embedding VO ---
    embedding_provider: Mapped[str] = mapped_column(String(32))
    embedding_model: Mapped[str] = mapped_column(String(128))
    vector_size: Mapped[int] = mapped_column(Integer)
    distance_function: Mapped[str] = mapped_column(String(16))

    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=_now, onupdate=_now, server_default=func.current_timestamp()
    )


class SourceDAO(KnowledgeBase):
    """A row of ``sources``: a document ingested into a knowledge space."""

    __tablename__ = "sources"
    __table_args__ = (
        CheckConstraint("kind IN ('pdf', 'wikipedia')", name="ck_sources_kind"),
        CheckConstraint("status IN ('pending', 'ready', 'failed')", name="ck_sources_status"),
        CheckConstraint("chunk_count >= 0", name="ck_sources_chunk_count"),
        CheckConstraint("error IS NULL OR status = 'failed'", name="ck_sources_error"),
        Index("idx_sources_knowledge_space_id", "knowledge_space_id", "created_at"),
        # a document is held once per knowledge space, unless the earlier attempt failed
        Index(
            "uq_sources_knowledge_space_id_content_hash",
            "knowledge_space_id",
            "content_hash",
            unique=True,
            sqlite_where=text("status <> 'failed'"),
            postgresql_where=text("status <> 'failed'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(36), unique=True)
    knowledge_space_id: Mapped[int] = mapped_column(
        ForeignKey(
            "knowledge_spaces.id",
            name="fk_sources_knowledge_space_id",
            ondelete="CASCADE",
            onupdate="CASCADE",
        )
    )
    kind: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(255))
    location: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(CHAR(64))  # SHA-256, hex
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=_now, onupdate=_now, server_default=func.current_timestamp()
    )
