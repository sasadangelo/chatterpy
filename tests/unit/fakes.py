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


class InMemoryVectorStore:
    """VectorStorePort kept in memory: search returns a collection's chunks in insertion order."""

    def __init__(self) -> None:
        self.collections: dict[str, list[str]] = {}
        self.searches: list[tuple[str, str, int]] = []
        self.closed = False

    def add_chunks(self, collection: str, chunks: list[str]) -> None:
        self.collections.setdefault(collection, []).extend(chunks)

    def search(self, collection: str, query: str, k: int) -> list[str]:
        self.searches.append((collection, query, k))
        return self.collections.get(collection, [])[:k]

    def close(self) -> None:
        self.closed = True


class FakeLoader:
    """SourceLoaderPort returning a fixed text and recording the sources it was given."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.loaded: list[object] = []

    def load(self, source: object) -> str:
        self.loaded.append(source)
        return self.text


class WordSplitter:
    """TextSplitterPort that makes one chunk per word."""

    def split(self, text: str) -> list[str]:
        return text.split()
