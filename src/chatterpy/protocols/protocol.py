# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from abc import ABC, abstractmethod
from collections.abc import Iterator

from langchain_core.language_models.base import LanguageModelInput
from langchain_core.messages import AIMessage, AIMessageChunk

from chatterpy.core import ProtocolConfig


class LLMProtocol(ABC):
    def __init__(self, config: ProtocolConfig) -> None:
        self._config: ProtocolConfig = config
        self.create_protocol()

    @abstractmethod
    def create_protocol(self) -> None:
        """Initialize the protocol client or model."""
        pass

    @abstractmethod
    def invoke(self, messages: LanguageModelInput) -> AIMessage:
        """Send a message to the LLM and return the AI response."""
        pass

    @abstractmethod
    def stream(self, messages: LanguageModelInput) -> Iterator[AIMessageChunk]:
        """Stream the LLM response chunk by chunk."""
        pass
