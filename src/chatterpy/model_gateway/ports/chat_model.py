# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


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


class ChatModelPort(Protocol):
    """A chat model of any provider: answers a list of messages, whole or fragment by fragment."""

    def invoke(self, messages: list[ChatMessage]) -> ChatMessage:
        """The model's answer to the messages."""
        ...

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        """The model's answer to the messages, as text fragments."""
        ...
