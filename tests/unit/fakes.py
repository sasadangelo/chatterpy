# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Test doubles for the ports and adapters the application services depend on."""

from collections.abc import Iterator

from chatterpy.model_gateway.ports.chat_model import ChatMessage, ChatRole


class FakeRetrieval:
    """Stands in for the Knowledge context behind the Conversation's RetrievalPort."""

    def __init__(self, enabled: bool = True, chunks: list[str] | None = None) -> None:
        self.enabled = enabled
        self.chunks = chunks
        self.created: list[str] = []
        self.deleted: list[str] = []
        self.questions: list[tuple[str, str]] = []

    def is_enabled(self) -> bool:
        return self.enabled

    def create_knowledge_space(self, knowledge_space_id: str) -> None:
        self.created.append(knowledge_space_id)

    def delete_knowledge_space(self, knowledge_space_id: str) -> None:
        self.deleted.append(knowledge_space_id)

    def retrieve(self, knowledge_space_id: str, question: str) -> list[str] | None:
        self.questions.append((knowledge_space_id, question))
        return self.chunks


class FakeChatModel:
    """ChatModelPort that streams a fixed answer in fragments and records the prompts it receives."""

    def __init__(self, fragments: list[str], summary: str = "the summary") -> None:
        self.fragments = fragments
        self.summary = summary
        self.streamed: list[list[ChatMessage]] = []
        self.invoked: list[list[ChatMessage]] = []

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        self.streamed.append(messages)
        yield from self.fragments

    def invoke(self, messages: list[ChatMessage]) -> ChatMessage:
        self.invoked.append(messages)
        return ChatMessage(role=ChatRole.ASSISTANT, content=self.summary)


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

    def delete_collection(self, collection: str) -> None:
        self.collections.pop(collection, None)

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
