# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""RetrievalService: knowledge spaces and their collections."""

from chatterpy.knowledge.application.retrieval_service import RetrievalService
from tests.unit.fakes import FakeDatabase

KS_ID = "123e4567-e89b-12d3-a456-426614174000"


class Opener:
    def __init__(self) -> None:
        self.opened: list[FakeDatabase] = []

    def __call__(self, collection_name: str) -> FakeDatabase:
        database = FakeDatabase(collection_name)
        self.opened.append(database)
        return database


def make(enabled: bool = True) -> tuple[RetrievalService, Opener]:
    opener = Opener()
    service = RetrievalService(
        enabled=enabled,
        embedding_provider="ollama",
        embedding_model="m",
        open_collection=opener,  # type: ignore[arg-type]
    )
    return service, opener


def test_created_knowledge_space_records_the_embedding_model() -> None:
    service, opener = make()

    service.create_knowledge_space(KS_ID)

    space = service.get_knowledge_space(KS_ID)
    assert space is not None
    assert (space.embedding_provider, space.embedding_model) == ("ollama", "m")
    assert opener.opened == []  # the collection opens on first use


def test_retrieve_opens_the_collection_once() -> None:
    service, opener = make()
    service.create_knowledge_space(KS_ID)
    service.store_chunks(KS_ID, ["a", "b"])

    assert service.retrieve(KS_ID, "q") == ["a", "b"]
    assert service.retrieve(KS_ID, "q") == ["a", "b"]
    assert [d.collection_name for d in opener.opened] == ["ks_123e4567_e89b_12d3_a456_426614174000"]


def test_disabled_or_unknown_knowledge_space_retrieves_nothing() -> None:
    disabled, opener = make(enabled=False)
    disabled.create_knowledge_space(KS_ID)
    enabled, _ = make()

    assert disabled.retrieve(KS_ID, "q") is None
    assert enabled.retrieve("unknown", "q") is None
    assert opener.opened == []


def test_chunks_can_be_stored_for_a_space_created_elsewhere() -> None:
    service, opener = make()

    service.store_chunks(KS_ID, ["a"])  # DataWaeve: the session lives in another process

    assert opener.opened[0].collection_name == "ks_123e4567_e89b_12d3_a456_426614174000"


def test_close_closes_every_collection() -> None:
    service, opener = make()
    service.store_chunks("one", ["a"])
    service.store_chunks("two", ["b"])

    service.close()

    assert all(d.closed for d in opener.opened)
