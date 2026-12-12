# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""RetrievalService: knowledge spaces and retrieval through the VectorStorePort."""

from chatterpy.knowledge.application.retrieval_service import RetrievalService
from tests.unit.fakes import InMemoryVectorStore

KS_ID = "123e4567-e89b-12d3-a456-426614174000"
COLLECTION = "ks_123e4567_e89b_12d3_a456_426614174000"


def make(enabled: bool = True, top_k: int = 10) -> tuple[RetrievalService, InMemoryVectorStore]:
    store = InMemoryVectorStore()
    service = RetrievalService(
        enabled=enabled, embedding_provider="ollama", embedding_model="m", vector_store=store, top_k_chunks=top_k
    )
    return service, store


def test_created_knowledge_space_records_the_embedding_model() -> None:
    service, store = make()

    service.create_knowledge_space(KS_ID)

    space = service.get_knowledge_space(KS_ID)
    assert space is not None
    assert (space.embedding_provider, space.embedding_model) == ("ollama", "m")
    assert store.collections == {}  # the collection is created on first use


def test_retrieve_searches_the_space_collection_with_top_k() -> None:
    service, store = make(top_k=2)
    service.create_knowledge_space(KS_ID)
    service.store_chunks(KS_ID, ["a", "b", "c"])

    assert service.retrieve(KS_ID, "q") == ["a", "b"]
    assert store.searches == [(COLLECTION, "q", 2)]


def test_disabled_or_unknown_knowledge_space_retrieves_nothing() -> None:
    disabled, disabled_store = make(enabled=False)
    disabled.create_knowledge_space(KS_ID)
    enabled, enabled_store = make()

    assert disabled.retrieve(KS_ID, "q") is None
    assert enabled.retrieve("unknown", "q") is None
    assert disabled_store.searches == enabled_store.searches == []


def test_chunks_can_be_stored_for_a_space_created_elsewhere() -> None:
    service, store = make()

    service.store_chunks(KS_ID, ["a"])  # DataWaeve: the session lives in another process

    assert store.collections == {COLLECTION: ["a"]}


def test_close_releases_the_vector_store() -> None:
    service, store = make()

    service.close()

    assert store.closed


def test_deleting_a_knowledge_space_deletes_its_collection() -> None:
    service, store = make()
    service.create_knowledge_space(KS_ID)
    service.store_chunks(KS_ID, ["a"])

    service.delete_knowledge_space(KS_ID)

    assert service.get_knowledge_space(KS_ID) is None
    assert COLLECTION not in store.collections
