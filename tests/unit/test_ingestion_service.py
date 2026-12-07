# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""IngestionService: documents into knowledge spaces."""

import pytest

from chatterpy.knowledge.application.ingestion_service import IngestionService
from chatterpy.knowledge.application.retrieval_service import RetrievalService
from tests.unit.fakes import FakeDatabase

KS_ID = "123e4567-e89b-12d3-a456-426614174000"


def make(enabled: bool = True) -> tuple[IngestionService, dict[str, FakeDatabase]]:
    databases: dict[str, FakeDatabase] = {}

    def open_collection(name: str) -> FakeDatabase:
        databases[name] = FakeDatabase(name)
        return databases[name]

    retrieval = RetrievalService(
        enabled=enabled,
        embedding_provider="ollama",
        embedding_model="m",
        open_collection=open_collection,  # type: ignore[arg-type]
    )
    retrieval.create_knowledge_space(KS_ID)
    return IngestionService(chunk_size=100, chunk_overlap=0, knowledge_spaces=retrieval), databases


def test_upload_is_refused_when_rag_is_disabled() -> None:
    service, databases = make(enabled=False)

    assert service.ingest_pdf(KS_ID, "a.pdf", b"%PDF") == (False, "RAG is not enabled for this session.")
    assert databases == {}


def test_upload_into_an_unknown_session_is_refused() -> None:
    service, _ = make()

    ok, _message = service.ingest_wikipedia("unknown", "https://en.wikipedia.org/wiki/Rome")

    assert ok is False


def test_invalid_wikipedia_url_is_refused() -> None:
    service, _ = make()

    assert service.ingest_wikipedia(KS_ID, "https://example.com/x") == (
        False,
        "Invalid Wikipedia URL: https://example.com/x",
    )


def test_sources_are_chunked_and_stored(monkeypatch: pytest.MonkeyPatch) -> None:
    service, databases = make()
    monkeypatch.setattr(service, "chunk_source", lambda source: [f"{source}-1", f"{source}-2"])

    total = service.ingest_sources(KS_ID, sources=["s1", "s2"])  # type: ignore[list-item]

    assert total == 4
    assert databases["ks_123e4567_e89b_12d3_a456_426614174000"].chunks == ["s1-1", "s1-2", "s2-1", "s2-2"]
