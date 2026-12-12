# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from dataclasses import dataclass
from enum import Enum


class ChatRole(Enum):
    """The roles every chat model understands."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


@dataclass(frozen=True)
class ChatMessage:
    """
    One message of a prompt, in the Model Gateway's own terms.

    The Model Gateway serves other contexts, so it does not use their types: Conversation translates its messages to
    these, and the adapters translate these to each provider library's.
    """

    role: ChatRole
    content: str
