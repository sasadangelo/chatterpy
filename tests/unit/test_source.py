# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Source: what makes two documents the same, and how ingestion moves its status."""

import pytest

from chatterpy.knowledge.domain.source import (
    Source,
    SourceKind,
    SourceStatus,
    content_hash,
    normalise_wikipedia_url,
    wikipedia_title,
)


def source() -> Source:
    return Source(knowledge_space_id="ks", kind=SourceKind.PDF, name="a.pdf", location="a.pdf", content_hash="h")


def test_a_new_source_is_pending_with_an_id() -> None:
    new = source()

    assert (new.status, new.chunk_count, new.error) == (SourceStatus.PENDING, 0, None)
    assert new.id and new.created_at.tzinfo is not None


def test_a_pending_source_becomes_ready_or_failed_once() -> None:
    ready, failed = source(), source()

    ready.mark_ready(chunk_count=3)
    failed.mark_failed("unreadable")

    assert (ready.status, ready.chunk_count) == (SourceStatus.READY, 3)
    assert (failed.status, failed.error) == (SourceStatus.FAILED, "unreadable")
    with pytest.raises(ValueError):
        ready.mark_failed("too late")
    with pytest.raises(ValueError):
        failed.mark_ready(1)


def test_only_a_failed_source_has_an_error() -> None:
    with pytest.raises(ValueError):
        Source("ks", SourceKind.PDF, "a.pdf", "a.pdf", "h", status=SourceStatus.READY, error="x")


def test_a_pdf_is_identified_by_its_bytes_not_its_name() -> None:
    assert content_hash(SourceKind.PDF, "a.pdf", b"%PDF") == content_hash(SourceKind.PDF, "b.pdf", b"%PDF")
    assert content_hash(SourceKind.PDF, "a.pdf", b"%PDF") != content_hash(SourceKind.PDF, "a.pdf", b"%PDF-2")
    with pytest.raises(ValueError):
        content_hash(SourceKind.PDF, "a.pdf")


@pytest.mark.parametrize(
    "url",
    [
        "https://en.wikipedia.org/wiki/Robinson_Crusoe",
        "http://en.wikipedia.org/wiki/Robinson_Crusoe/",
        "https://EN.m.wikipedia.org/wiki/Robinson%20Crusoe#Plot",
        "https://en.wikipedia.org/wiki/Robinson_Crusoe?oldformat=true",
        "en.wikipedia.org/wiki/Robinson Crusoe",
    ],
)
def test_urls_of_the_same_wikipedia_page_are_one_document(url: str) -> None:
    assert normalise_wikipedia_url(url) == "https://en.wikipedia.org/wiki/Robinson_Crusoe"
    assert content_hash(SourceKind.WIKIPEDIA, url) == content_hash(
        SourceKind.WIKIPEDIA, "https://en.wikipedia.org/wiki/Robinson_Crusoe"
    )


def test_language_editions_are_different_documents() -> None:
    assert content_hash(SourceKind.WIKIPEDIA, "https://it.wikipedia.org/wiki/Roma") != content_hash(
        SourceKind.WIKIPEDIA, "https://es.wikipedia.org/wiki/Roma"
    )


def test_the_title_of_a_wikipedia_page_is_decoded() -> None:
    assert wikipedia_title("https://it.wikipedia.org/wiki/Citt%C3%A0_del_Vaticano") == "Città del Vaticano"
