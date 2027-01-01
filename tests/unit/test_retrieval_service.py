# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""RetrievalService: knowledge spaces kept by their repository, retrieval through the VectorStorePort."""

from loguru import logger

from chatterpy.knowledge.application.retrieval_service import RetrievalService
from chatterpy.knowledge.domain.knowledge_space import Embedding, KnowledgeSpace
from tests.unit.fakes import EMBEDDING, InMemoryKnowledgeSpaceRepository, InMemoryVectorStore

KS_ID = "123e4567-e89b-12d3-a456-426614174000"
COLLECTION = "ks_123e4567_e89b_12d3_a456_426614174000"


def make(
    enabled: bool = True,
    top_k: int = 10,
    embedding: Embedding = EMBEDDING,
    min_score: float | None = None,
    scores: dict[str, float] | None = None,
) -> tuple[RetrievalService, InMemoryVectorStore, InMemoryKnowledgeSpaceRepository]:
    store, spaces = InMemoryVectorStore(scores=scores), InMemoryKnowledgeSpaceRepository()
    service = RetrievalService(
        enabled=enabled,
        embedding=embedding,
        knowledge_spaces=spaces,
        vector_store=store,
        top_k_chunks=top_k,
        min_relevance_score=min_score,
    )
    return service, store, spaces


def space(service: RetrievalService) -> KnowledgeSpace:
    found = service.get_knowledge_space(KS_ID)
    assert found is not None
    return found


def test_created_knowledge_space_is_kept_with_the_configured_embedding() -> None:
    service, store, spaces = make()

    service.create_knowledge_space(KS_ID)

    assert spaces.get(KS_ID) is not None
    assert space(service).embedding == EMBEDDING
    assert store.collections == {}  # the collection is created on first use


def test_retrieve_searches_the_space_collection_with_top_k() -> None:
    service, store, _ = make(top_k=2)
    service.create_knowledge_space(KS_ID)
    service.store_chunks(space(service), ["a", "b", "c"], source_id="s1")

    assert service.retrieve(KS_ID, "q") == ["a", "b"]
    assert store.searches == [(COLLECTION, "q", 2)]
    assert store.source_ids == {COLLECTION: ["s1", "s1", "s1"]}


def test_chunks_below_the_minimum_score_are_left_out() -> None:
    service, _, _ = make(min_score=0.5, scores={"above": 0.9, "equal": 0.5, "below": 0.49})
    service.create_knowledge_space(KS_ID)
    service.store_chunks(space(service), ["above", "equal", "below"], source_id="s1")

    assert service.retrieve(KS_ID, "q") == ["above", "equal"]


def test_nothing_is_retrieved_when_every_chunk_is_below_the_minimum_score() -> None:
    service, _, _ = make(min_score=0.5, scores={"a": 0.2, "b": 0.1})
    service.create_knowledge_space(KS_ID)
    service.store_chunks(space(service), ["a", "b"], source_id="s1")

    assert service.retrieve(KS_ID, "hello") is None


def test_without_a_minimum_score_every_chunk_is_kept() -> None:
    service, _, _ = make(min_score=None, scores={"a": 0.2, "b": -0.3})
    service.create_knowledge_space(KS_ID)
    service.store_chunks(space(service), ["a", "b"], source_id="s1")

    assert service.retrieve(KS_ID, "hello") == ["a", "b"]


def test_each_retrieval_logs_the_chunks_kept_and_the_best_score() -> None:
    service, _, _ = make(min_score=0.5, scores={"a": 0.9, "b": 0.3, "c": 0.7})
    service.create_knowledge_space(KS_ID)
    service.store_chunks(space(service), ["a", "b", "c"], source_id="s1")
    messages: list[str] = []
    sink = logger.add(lambda message: messages.append(message.record["message"]), level="INFO")
    try:
        service.retrieve(KS_ID, "q")
    finally:
        logger.remove(sink)

    assert f"Retrieval for {KS_ID}: kept 2 of 3 chunks (best score: 0.900, minimum: 0.5)" in messages


def test_an_empty_knowledge_space_retrieves_nothing() -> None:
    service, _, _ = make(min_score=0.5)
    service.create_knowledge_space(KS_ID)

    assert service.retrieve(KS_ID, "q") is None


def test_disabled_or_unknown_knowledge_space_retrieves_nothing() -> None:
    disabled, disabled_store, _ = make(enabled=False)
    disabled.create_knowledge_space(KS_ID)
    enabled, enabled_store, _ = make()

    assert disabled.retrieve(KS_ID, "q") is None
    assert enabled.retrieve("unknown", "q") is None
    assert disabled_store.searches == enabled_store.searches == []


def test_a_space_embedded_with_another_model_is_not_searched() -> None:
    service, store, spaces = make(embedding=Embedding("ollama", "other-model", 1024, "Cosine"))
    spaces.add(KnowledgeSpace(knowledge_space_id=KS_ID, embedding=EMBEDDING))

    assert service.retrieve(KS_ID, "q") is None
    assert store.searches == []
    assert "embedded with m (768 dimensions)" in (service.embedding_mismatch(space(service)) or "")


def test_close_releases_the_vector_store() -> None:
    service, store, _ = make()

    service.close()

    assert store.closed


def test_deleting_a_knowledge_space_deletes_it_and_its_collection() -> None:
    service, store, spaces = make()
    service.create_knowledge_space(KS_ID)
    service.store_chunks(space(service), ["a"], source_id="s1")

    service.delete_knowledge_space(KS_ID)

    assert spaces.get(KS_ID) is None
    assert COLLECTION not in store.collections


def test_deleting_an_unknown_knowledge_space_does_nothing() -> None:
    service, store, _ = make()

    service.delete_knowledge_space("unknown")

    assert store.collections == {}
