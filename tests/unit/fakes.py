# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Test doubles for the ports and adapters the application services depend on."""

from collections.abc import Iterator, Mapping

from chatterpy.conversation.domain.decoding_parameters import DecodingParameters
from chatterpy.conversation.domain.session_settings import SessionSettings
from chatterpy.knowledge.application.ingestion_service import IngestionService
from chatterpy.knowledge.application.retrieval_service import RetrievalService
from chatterpy.knowledge.domain.knowledge_space import Embedding, KnowledgeSpace
from chatterpy.knowledge.domain.scored_chunk import ScoredChunk
from chatterpy.knowledge.domain.source import Source, SourceKind, SourceStatus
from chatterpy.knowledge.ports.source_repository import DuplicateSourceError, UnknownKnowledgeSpaceError
from chatterpy.model_gateway.ports.chat_model import ChatMessage, ChatModelPort, ChatRole
from chatterpy.model_gateway.ports.chat_model_factory import ModelSettings, ModelUnavailableError

KS_ID = "123e4567-e89b-12d3-a456-426614174000"
EMBEDDING = Embedding(provider="ollama", model="m", vector_size=768, distance_function="Cosine")
SETTINGS = SessionSettings(
    provider="ollama", model="m", parameters=DecodingParameters(temperature=0.9), system_message="sys"
)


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


class FakeChatModelFactory:
    """
    ChatModelFactoryPort on fake chat models, by name. Every model is an Ollama one at temperature 0.9, unless given
    other parameters, and a model in `broken` cannot be set up.
    """

    def __init__(
        self,
        models: dict[str, FakeChatModel] | None = None,
        parameters: dict[str, dict[str, object]] | None = None,
        broken: tuple[str, ...] = (),
    ) -> None:
        self.models = models or {"m": FakeChatModel(fragments=["Hel", "lo"])}
        self.parameters = parameters or {}
        self.broken = broken
        self.requested: list[tuple[str, str, dict[str, float | None]]] = []

    def available_models(self) -> list[ModelSettings]:
        return [
            ModelSettings("ollama", "http://localhost", name, self.parameters.get(name, {"temperature": 0.9}))
            for name in self.models
        ]

    def find(self, provider: str, model: str) -> ModelSettings:
        for settings in self.available_models():
            if (settings.provider, settings.model) == (provider, model):
                return settings
        raise ModelUnavailableError(f"{model} ({provider}) is not available.")

    def get(self, provider: str, model: str, parameters: Mapping[str, float | None]) -> ChatModelPort:
        self.find(provider, model)
        if model in self.broken:
            raise ModelUnavailableError(f"{model} ({provider}) cannot be set up.")
        self.requested.append((provider, model, dict(parameters)))
        return self.models[model]

    def ignored_parameters(self, provider: str) -> frozenset[str]:
        return frozenset()


class InMemoryVectorStore:
    """
    VectorStorePort kept in memory: search returns a collection's chunks in insertion order.

    The score of each chunk is looked up by its text in `scores`; a chunk that is not there scores 1.0.
    """

    def __init__(self, fail_with: Exception | None = None, scores: dict[str, float] | None = None) -> None:
        self.collections: dict[str, list[str]] = {}
        self.source_ids: dict[str, list[str]] = {}
        self.searches: list[tuple[str, str, int]] = []
        self.closed = False
        self.fail_with = fail_with
        self.scores: dict[str, float] = scores or {}

    def add_chunks(self, collection: str, chunks: list[str], source_id: str) -> None:
        if self.fail_with is not None:
            raise self.fail_with
        self.collections.setdefault(collection, []).extend(chunks)
        self.source_ids.setdefault(collection, []).extend([source_id] * len(chunks))

    def search(self, collection: str, query: str, k: int) -> list[ScoredChunk]:
        self.searches.append((collection, query, k))
        return [ScoredChunk(chunk, self.scores.get(chunk, 1.0)) for chunk in self.collections.get(collection, [])[:k]]

    def delete_collection(self, collection: str) -> None:
        self.collections.pop(collection, None)

    def close(self) -> None:
        self.closed = True


class FakeLoader:
    """SourceLoaderPort returning a fixed text and recording the locations and contents it was given."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.loaded: list[tuple[str, bytes | None]] = []

    def load(self, location: str, content: bytes | None = None) -> str:
        self.loaded.append((location, content))
        return self.text


class InMemoryKnowledgeSpaceRepository:
    """KnowledgeSpaceRepositoryPort in memory; deleting a knowledge space deletes its sources, as the database does."""

    def __init__(self, sources: "InMemorySourceRepository | None" = None) -> None:
        self.spaces: dict[str, KnowledgeSpace] = {}
        self.sources = sources

    def add(self, knowledge_space: KnowledgeSpace) -> None:
        self.spaces[knowledge_space.id] = knowledge_space

    def get(self, knowledge_space_id: str) -> KnowledgeSpace | None:
        return self.spaces.get(knowledge_space_id)

    def delete(self, knowledge_space_id: str) -> bool:
        if self.sources is not None:
            self.sources.sources = [s for s in self.sources.sources if s.knowledge_space_id != knowledge_space_id]
        return self.spaces.pop(knowledge_space_id, None) is not None


class InMemorySourceRepository:
    """SourceRepositoryPort in memory, refusing duplicates as the database's partial unique index does."""

    def __init__(self, knowledge_spaces: InMemoryKnowledgeSpaceRepository | None = None) -> None:
        self.sources: list[Source] = []
        self.knowledge_spaces = knowledge_spaces
        self.saved: list[tuple[str, SourceStatus]] = []

    def add(self, source: Source) -> None:
        if self.knowledge_spaces is not None and self.knowledge_spaces.get(source.knowledge_space_id) is None:
            raise UnknownKnowledgeSpaceError(source.knowledge_space_id)
        for held in self.sources:
            same = (held.knowledge_space_id, held.content_hash) == (source.knowledge_space_id, source.content_hash)
            if same and held.status is not SourceStatus.FAILED:
                raise DuplicateSourceError(source)
        self.sources.append(source)

    def save(self, source: Source) -> None:
        self.saved.append((source.id, source.status))

    def list(self, knowledge_space_id: str) -> list[Source]:
        return [source for source in self.sources if source.knowledge_space_id == knowledge_space_id]


class WordSplitter:
    """TextSplitterPort that makes one chunk per word."""

    def split(self, text: str) -> list[str]:
        return text.split()


class Ingestion:
    """An IngestionService on fakes, with one knowledge space."""

    def __init__(
        self,
        enabled: bool = True,
        pdf_text: str = "pdf text",
        wiki_text: str = "wiki page",
        store: InMemoryVectorStore | None = None,
        embedding: Embedding = EMBEDDING,
    ) -> None:
        self.store = store or InMemoryVectorStore()
        self.spaces = InMemoryKnowledgeSpaceRepository()
        self.sources = InMemorySourceRepository(self.spaces)
        self.spaces.sources = self.sources
        self.retrieval = RetrievalService(
            enabled=enabled, embedding=embedding, knowledge_spaces=self.spaces, vector_store=self.store, top_k_chunks=10
        )
        self.spaces.add(KnowledgeSpace(knowledge_space_id=KS_ID, embedding=EMBEDDING))
        self.pdf, self.wiki = FakeLoader(pdf_text), FakeLoader(wiki_text)
        self.service = IngestionService(
            loaders={SourceKind.PDF: self.pdf, SourceKind.WIKIPEDIA: self.wiki},
            text_splitter=WordSplitter(),
            knowledge_spaces=self.retrieval,
            sources=self.sources,
        )
