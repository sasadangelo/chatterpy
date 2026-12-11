# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Iterator
from typing import Protocol

# The messages are still LangChain's: the domain's own Message type, and the conversion in the adapters, come in
# migration step 0.6.
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage


class ChatModelPort(Protocol):
    """A chat model of any provider: answers a list of messages, whole or fragment by fragment."""

    def invoke(self, messages: list[BaseMessage]) -> AIMessage:
        """The model's answer to the messages."""
        ...

    def stream(self, messages: list[BaseMessage]) -> Iterator[AIMessageChunk]:
        """The model's answer to the messages, fragment by fragment."""
        ...
