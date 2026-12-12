# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Iterator
from typing import Protocol

from chatterpy.model_gateway.domain.chat_message import ChatMessage, ChatRole

# ChatMessage and ChatRole are part of the port's language: other contexts import them from here
__all__ = ["ChatMessage", "ChatModelPort", "ChatRole"]


class ChatModelPort(Protocol):
    """A chat model of any provider: answers a list of messages, whole or fragment by fragment."""

    def invoke(self, messages: list[ChatMessage]) -> ChatMessage:
        """The model's answer to the messages."""
        ...

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        """The model's answer to the messages, as text fragments."""
        ...
