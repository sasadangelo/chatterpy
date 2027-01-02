# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""
The Conversation context's tables: sessions and messages (see docs/db-design.md).

The context has its own declarative base, so its tables cannot reference another context's: a session knows its
knowledge space by UUID only. Only the repository adapters of this package use these data-access objects.
"""

from datetime import UTC, datetime

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from chatterpy.conversation.domain.session import Session
from chatterpy.core.database import UtcDateTime


def _now() -> datetime:
    return datetime.now(UTC)


class ConversationBase(DeclarativeBase):
    """Declarative base of the Conversation context's tables."""


class SessionDAO(ConversationBase):
    """A row of ``sessions``: one conversation thread."""

    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint("length(name) BETWEEN 1 AND 43", name="ck_sessions_name_length"),
        # the settings are stored together or not at all; only the decoding parameters can be missing among stored ones
        CheckConstraint(
            "(provider IS NULL AND model IS NULL AND temperature IS NULL AND max_tokens IS NULL AND top_k IS NULL "
            "AND top_p IS NULL AND repeat_penalty IS NULL AND context_size IS NULL AND system_message IS NULL "
            "AND rag_enabled IS NULL) OR (provider IS NOT NULL AND model IS NOT NULL AND system_message IS NOT NULL "
            "AND rag_enabled IS NOT NULL)",
            name="ck_sessions_settings",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(36), unique=True)
    name: Mapped[str] = mapped_column(String(43), default=Session.DEFAULT_NAME, server_default=Session.DEFAULT_NAME)
    knowledge_space_id: Mapped[str] = mapped_column(String(36), unique=True)  # another context's UUID: no FK

    # NULL in the sessions created before they had settings, which follow the defaults of the configuration
    provider: Mapped[str | None] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(128))
    system_message: Mapped[str | None] = mapped_column(Text)
    rag_enabled: Mapped[bool | None] = mapped_column(Boolean)
    # the decoding parameters: NULL with a model means the provider's default
    temperature: Mapped[float | None] = mapped_column(Float)
    max_tokens: Mapped[int | None] = mapped_column(Integer)
    top_k: Mapped[int | None] = mapped_column(Integer)
    top_p: Mapped[float | None] = mapped_column(Float)
    repeat_penalty: Mapped[float | None] = mapped_column(Float)
    context_size: Mapped[int | None] = mapped_column(Integer)

    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=_now, onupdate=_now, server_default=func.current_timestamp()
    )


class MessageDAO(ConversationBase):
    """A row of ``messages``: a question or an answer, in the order of ``id``."""

    __tablename__ = "messages"
    __table_args__ = (
        # retrieved context and summaries are built for one prompt and never stored
        CheckConstraint("role IN ('user', 'assistant')", name="ck_messages_role"),
        Index("idx_messages_session_id", "session_id", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("sessions.id", name="fk_messages_session_id", ondelete="CASCADE", onupdate="CASCADE")
    )
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    # a JSON object; "metadata" is reserved by SQLAlchemy's declarative classes
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")

    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=_now, onupdate=_now, server_default=func.current_timestamp()
    )
