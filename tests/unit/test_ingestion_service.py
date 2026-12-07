# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""IngestionService: documents into knowledge spaces, through loaders, a splitter and the vector store."""

from chatterpy.knowledge.application.ingestion_service import IngestionService
from chatterpy.knowledge.application.retrieval_service import RetrievalService
from chatterpy.knowledge.domain.source import Source, SourceKind
from tests.unit.fakes import FakeLoader, InMemoryVectorStore, WordSplitter

KS_ID = "123e4567-e89b-12d3-a456-426614174000"
COLLECTION = "ks_123e4567_e89b_12d3_a456_426614174000"


def make(
    enabled: bool = True, pdf_text: str = "pdf text", wiki_text: str = "wiki page"
) -> tuple[IngestionService, InMemoryVectorStore, FakeLoader, FakeLoader]:
    store = InMemoryVectorStore()
    retrieval = RetrievalService(
        enabled=enabled, embedding_provider="ollama", embedding_model="m", vector_store=store, top_k_chunks=10
    )
    retrieval.create_knowledge_space(KS_ID)
    pdf, wiki = FakeLoader(pdf_text), FakeLoader(wiki_text)
    service = IngestionService(
        loaders={SourceKind.PDF: pdf, SourceKind.WIKIPEDIA: wiki},
        text_splitter=WordSplitter(),
        knowledge_spaces=retrieval,
    )
    return service, store, pdf, wiki


def test_uploaded_pdf_is_loaded_from_its_content_split_and_stored() -> None:
    service, store, pdf, _ = make()

    result = service.ingest_pdf(KS_ID, "a.pdf", b"%PDF")

    assert result == (True, "Ingested 2 chunks from 'a.pdf' into this session.")
    assert pdf.loaded == [Source(kind=SourceKind.PDF, location="a.pdf", content=b"%PDF")]
    assert store.collections == {COLLECTION: ["pdf", "text"]}


def test_wikipedia_page_uses_the_wikipedia_loader() -> None:
    service, store, pdf, wiki = make()

    ok, _ = service.ingest_wikipedia(KS_ID, "https://en.wikipedia.org/wiki/Rome")

    assert ok is True
    assert wiki.loaded == [Source(kind=SourceKind.WIKIPEDIA, location="https://en.wikipedia.org/wiki/Rome")]
    assert pdf.loaded == []
    assert store.collections == {COLLECTION: ["wiki", "page"]}


def test_upload_is_refused_when_rag_is_disabled() -> None:
    service, store, pdf, _ = make(enabled=False)

    assert service.ingest_pdf(KS_ID, "a.pdf", b"%PDF") == (False, "RAG is not enabled for this session.")
    assert pdf.loaded == []
    assert store.collections == {}


def test_upload_into_an_unknown_session_is_refused() -> None:
    service, _, _, _ = make()

    ok, _message = service.ingest_wikipedia("unknown", "https://en.wikipedia.org/wiki/Rome")

    assert ok is False


def test_invalid_wikipedia_url_is_refused() -> None:
    service, _, _, wiki = make()

    assert service.ingest_wikipedia(KS_ID, "https://example.com/x") == (
        False,
        "Invalid Wikipedia URL: https://example.com/x",
    )
    assert wiki.loaded == []


def test_empty_document_is_reported_and_nothing_is_stored() -> None:
    service, store, _, _ = make(pdf_text="")

    assert service.ingest_pdf(KS_ID, "empty.pdf", b"%PDF") == (False, "No content could be extracted from 'empty.pdf'.")
    assert store.collections == {}


def test_datawaeve_sources_are_stored_in_the_given_space() -> None:
    service, store, _, _ = make()
    sources = [Source(SourceKind.PDF, "a.pdf"), Source(SourceKind.WIKIPEDIA, "https://en.wikipedia.org/wiki/Rome")]

    total = service.ingest_sources(KS_ID, sources)

    assert total == 4
    assert store.collections == {COLLECTION: ["pdf", "text", "wiki", "page"]}
