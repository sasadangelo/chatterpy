# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Test doubles for the ports and adapters the application services depend on."""

from collections.abc import Iterator

from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage


class FakeRetrieval:
    """Stands in for the Knowledge context behind the Conversation's RetrievalPort."""

    def __init__(self, enabled: bool = True, chunks: list[str] | None = None) -> None:
        self.enabled = enabled
        self.chunks = chunks
        self.created: list[str] = []
        self.questions: list[tuple[str, str]] = []

    def is_enabled(self) -> bool:
        return self.enabled

    def create_knowledge_space(self, knowledge_space_id: str) -> None:
        self.created.append(knowledge_space_id)

    def retrieve(self, knowledge_space_id: str, question: str) -> list[str] | None:
        self.questions.append((knowledge_space_id, question))
        return self.chunks


class FakeProtocol:
    """Stands in for an LLMProtocol: streams a fixed answer in fragments."""

    def __init__(self, fragments: list[str]) -> None:
        self.fragments = fragments
        self.received: list[list[BaseMessage]] = []

    def stream(self, messages: list[BaseMessage]) -> Iterator[AIMessageChunk]:
        self.received.append(messages)
        for fragment in self.fragments:
            yield AIMessageChunk(content=fragment)

    def invoke(self, messages: list[BaseMessage]) -> AIMessage:
        self.received.append(messages)
        return AIMessage(content="".join(self.fragments))


class FakeDatabase:
    """Stands in for QdrantDatabase: one collection kept in memory."""

    def __init__(self, collection_name: str) -> None:
        self.collection_name = collection_name
        self.chunks: list[str] = []
        self.closed = False

    def store(self, chunks: list[str]) -> None:
        self.chunks.extend(chunks)

    def get_context(self, user_message: str) -> list[str] | None:
        return list(self.chunks)

    def close(self) -> None:
        self.closed = True
