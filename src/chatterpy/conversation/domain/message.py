# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum


class Role(Enum):
    """Who a message comes from, or what it carries."""

    USER = "user"  # a question
    ASSISTANT = "assistant"  # an answer
    CONTEXT = "context"  # retrieved context, for the current question only: never stored in the history
    SUMMARY = "summary"  # the older part of a history, summarised for the model


@dataclass(frozen=True)
class Message:
    """One element of a conversation, or of the prompt built for the model. No framework types."""

    role: Role
    content: str
    metadata: Mapping[str, object] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
