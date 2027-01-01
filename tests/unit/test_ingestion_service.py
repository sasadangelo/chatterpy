# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""IngestionService: each document recorded as a Source, stored once per knowledge space, ready or failed."""

import hashlib

from chatterpy.knowledge.application.ingestion_service import IngestionService
from chatterpy.knowledge.application.retrieval_service import RetrievalService
from chatterpy.knowledge.domain.knowledge_space import Embedding, KnowledgeSpace
from chatterpy.knowledge.domain.source import SourceKind, SourceStatus
from tests.unit.fakes import (
    EMBEDDING,
    FakeLoader,
    InMemoryKnowledgeSpaceRepository,
    InMemorySourceRepository,
    InMemoryVectorStore,
    WordSplitter,
)

KS_ID = "123e4567-e89b-12d3-a456-426614174000"
COLLECTION = "ks_123e4567_e89b_12d3_a456_426614174000"
ROME = "https://en.wikipedia.org/wiki/Rome"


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


def test_pdf_is_loaded_from_its_content_split_stored_and_recorded_as_ready() -> None:
    ingestion = Ingestion()

    result = ingestion.service.ingest_pdf(KS_ID, "a.pdf", b"%PDF")

    assert result == (True, "Ingested 2 chunks from 'a.pdf' into this session.")
    assert ingestion.pdf.loaded == [("a.pdf", b"%PDF")]
    assert ingestion.store.collections == {COLLECTION: ["pdf", "text"]}
    [source] = ingestion.service.list_sources(KS_ID)
    assert (source.kind, source.name, source.status, source.chunk_count) == (
        SourceKind.PDF,
        "a.pdf",
        SourceStatus.READY,
        2,
    )
    assert source.content_hash == hashlib.sha256(b"%PDF").hexdigest()
    assert ingestion.store.source_ids == {COLLECTION: [source.id, source.id]}


def test_a_pdf_read_from_disk_is_named_after_its_file_and_keeps_its_path() -> None:
    ingestion = Ingestion()

    ingestion.service.ingest_pdf(KS_ID, "/docs/a.pdf", b"%PDF", location="/docs/a.pdf")

    [source] = ingestion.service.list_sources(KS_ID)
    assert (source.name, source.location) == ("a.pdf", "/docs/a.pdf")


def test_wikipedia_page_uses_the_wikipedia_loader_and_its_title() -> None:
    ingestion = Ingestion()

    ok, _ = ingestion.service.ingest_wikipedia(KS_ID, "https://en.wikipedia.org/wiki/Robinson_Crusoe")

    assert ok is True
    assert ingestion.wiki.loaded == [("https://en.wikipedia.org/wiki/Robinson_Crusoe", None)]
    assert ingestion.pdf.loaded == []
    assert [source.name for source in ingestion.service.list_sources(KS_ID)] == ["Robinson Crusoe"]


def test_the_same_pdf_is_refused_even_with_another_name() -> None:
    ingestion = Ingestion()
    ingestion.service.ingest_pdf(KS_ID, "a.pdf", b"%PDF")

    result = ingestion.service.ingest_pdf(KS_ID, "copy of a.pdf", b"%PDF")

    assert result == (False, "'copy of a.pdf' is already in this session.")
    assert ingestion.pdf.loaded == [("a.pdf", b"%PDF")]  # not loaded again
    assert ingestion.store.collections == {COLLECTION: ["pdf", "text"]}
    assert len(ingestion.service.list_sources(KS_ID)) == 1


def test_the_same_wikipedia_page_is_refused_whatever_the_spelling_of_its_url() -> None:
    ingestion = Ingestion()
    ingestion.service.ingest_wikipedia(KS_ID, ROME)

    ok, message = ingestion.service.ingest_wikipedia(KS_ID, "https://en.m.wikipedia.org/wiki/Rome#History")

    assert (ok, message) == (False, "'Rome' is already in this session.")


def test_a_document_that_failed_can_be_added_again() -> None:
    ingestion = Ingestion(pdf_text="")
    assert ingestion.service.ingest_pdf(KS_ID, "a.pdf", b"%PDF") == (
        False,
        "No content could be extracted from 'a.pdf'.",
    )
    ingestion.pdf.text = "now readable"

    assert ingestion.service.ingest_pdf(KS_ID, "a.pdf", b"%PDF")[0] is True
    statuses = [(source.status, source.error) for source in ingestion.service.list_sources(KS_ID)]
    assert statuses == [(SourceStatus.FAILED, "No content could be extracted"), (SourceStatus.READY, None)]


def test_an_error_while_storing_marks_the_source_failed_and_is_reported() -> None:
    ingestion = Ingestion(store=InMemoryVectorStore(fail_with=ConnectionError("Ollama is down")))

    assert ingestion.service.ingest_wikipedia(KS_ID, ROME) == (False, "'Rome' could not be added: Ollama is down")

    [source] = ingestion.service.list_sources(KS_ID)
    assert (source.status, source.error) == (SourceStatus.FAILED, "Ollama is down")


def test_documents_are_refused_when_rag_is_disabled() -> None:
    ingestion = Ingestion(enabled=False)

    assert ingestion.service.ingest_pdf(KS_ID, "a.pdf", b"%PDF") == (False, "RAG is not enabled.")
    assert ingestion.pdf.loaded == []
    assert ingestion.service.list_sources(KS_ID) == []


def test_documents_for_an_unknown_session_are_refused() -> None:
    ingestion = Ingestion()

    assert ingestion.service.ingest_wikipedia("unknown", ROME) == (False, "No session with ID unknown.")
    assert ingestion.wiki.loaded == []


def test_documents_are_refused_when_the_session_was_embedded_with_another_model() -> None:
    ingestion = Ingestion(embedding=Embedding("ollama", "other-model", 1024, "Cosine"))

    ok, message = ingestion.service.ingest_pdf(KS_ID, "a.pdf", b"%PDF")

    assert ok is False
    assert message.startswith("'a.pdf' was not added. The documents of this session were embedded with m")
    assert ingestion.store.collections == {}


def test_invalid_wikipedia_url_is_refused() -> None:
    ingestion = Ingestion()

    assert ingestion.service.ingest_wikipedia(KS_ID, "https://example.com/x") == (
        False,
        "Invalid Wikipedia URL: https://example.com/x",
    )
    assert ingestion.wiki.loaded == []


def test_deleting_the_knowledge_space_deletes_its_sources() -> None:
    ingestion = Ingestion()
    ingestion.service.ingest_pdf(KS_ID, "a.pdf", b"%PDF")

    ingestion.retrieval.delete_knowledge_space(KS_ID)

    assert ingestion.service.list_sources(KS_ID) == []
