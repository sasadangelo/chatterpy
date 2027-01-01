# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""PDF files found by path, and added to a session by the chat CLI's /add and by DataWaeve."""

from pathlib import Path

import pytest

from chatterpy.bootstrap import KnowledgeServices
from chatterpy.interfaces.cli.add_documents import USAGE, add_documents
from chatterpy.interfaces.datawaeve.datawaeve_cli import DataWeaveCLI
from chatterpy.interfaces.pdf_files import find_pdf_files
from tests.unit.fakes import KS_ID, Ingestion


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """Two PDF files, a text file and a subfolder with a PDF file."""
    folder = tmp_path / "My Documents"
    (folder / "sub").mkdir(parents=True)
    (folder / "b.PDF").write_bytes(b"%PDF b")
    (folder / "a.pdf").write_bytes(b"%PDF a")
    (folder / "notes.txt").write_text("notes")
    (folder / "sub" / "c.pdf").write_bytes(b"%PDF c")
    return folder


def add(ingestion: Ingestion, location: str) -> list[tuple[bool, str]]:
    knowledge = KnowledgeServices(retrieval=ingestion.retrieval, ingestion=ingestion.service)
    return list(add_documents(knowledge, KS_ID, location))


def names(ingestion: Ingestion) -> list[str]:
    return [source.name for source in ingestion.service.list_sources(KS_ID)]


def test_a_folder_gives_its_pdf_files_by_name_without_subfolders(folder: Path) -> None:
    assert find_pdf_files(str(folder)) == [folder / "a.pdf", folder / "b.PDF"]


def test_home_is_expanded(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(folder))

    assert find_pdf_files("~/a.pdf") == [folder / "a.pdf"]


def test_a_path_that_cannot_be_read_is_reported(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def denied(_: Path) -> None:
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(Path, "iterdir", denied)

    with pytest.raises(ValueError, match="Path cannot be read: .*Permission denied"):
        find_pdf_files(str(folder))


def test_add_a_pdf_file(folder: Path) -> None:
    ingestion = Ingestion()

    assert add(ingestion, str(folder / "a.pdf")) == [(True, "Ingested 2 chunks from 'a.pdf' into this session.")]
    [source] = ingestion.service.list_sources(KS_ID)
    assert (source.name, source.location) == ("a.pdf", str(folder / "a.pdf"))


@pytest.mark.parametrize("quote", ['"', "'"])
def test_add_a_path_in_quotes(folder: Path, quote: str) -> None:
    ingestion = Ingestion()

    add(ingestion, f" {quote}{folder / 'a.pdf'}{quote} ")

    assert names(ingestion) == ["a.pdf"]


def test_add_a_folder_as_one_document_per_file(folder: Path) -> None:
    ingestion = Ingestion()

    assert [success for success, _ in add(ingestion, str(folder))] == [True, True]
    assert names(ingestion) == ["a.pdf", "b.PDF"]


def test_add_a_wikipedia_page() -> None:
    ingestion = Ingestion()

    assert add(ingestion, "https://en.wikipedia.org/wiki/Rome") == [
        (True, "Ingested 2 chunks from 'Rome' into this session.")
    ]


def test_add_reports_a_duplicate_and_goes_on(folder: Path) -> None:
    ingestion = Ingestion()
    add(ingestion, str(folder / "a.pdf"))

    assert add(ingestion, str(folder)) == [
        (False, "'a.pdf' is already in this session."),
        (True, "Ingested 2 chunks from 'b.PDF' into this session."),
    ]


def test_add_reports_a_file_that_cannot_be_read_and_goes_on(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ingestion = Ingestion()
    read_bytes = Path.read_bytes

    def denied_for_a(path: Path) -> bytes:
        if path.name == "a.pdf":
            raise PermissionError(13, "Permission denied")
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", denied_for_a)

    assert add(ingestion, str(folder))[0] == (False, "'a.pdf' could not be read: Permission denied")
    assert names(ingestion) == ["b.PDF"]


def test_add_explains_a_wrong_location(folder: Path) -> None:
    ingestion = Ingestion()
    empty, missing, notes = folder / "empty", folder / "missing.pdf", folder / "notes.txt"
    empty.mkdir()

    assert add(ingestion, str(missing)) == [(False, f"Invalid path or unsupported format: {missing}")]
    assert add(ingestion, str(notes)) == [(False, f"Invalid path or unsupported format: {notes}")]
    assert add(ingestion, str(empty)) == [(False, f"No PDF files found in directory: {empty}")]
    assert add(ingestion, "https://example.com/x") == [(False, "Invalid Wikipedia URL: https://example.com/x")]
    assert add(ingestion, "  ") == [(False, USAGE)]
    assert names(ingestion) == []


def test_add_says_once_that_rag_is_disabled(folder: Path) -> None:
    [(success, message)] = add(Ingestion(enabled=False), str(folder))

    assert success is False
    assert "RAG is disabled" in message and "rag.enabled: true" in message


def test_datawaeve_reports_wrong_paths_and_ingests_the_others(folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ingestion = Ingestion()
    datawaeve = DataWeaveCLI(ingestion_service=ingestion.service)

    datawaeve.load_pdf_sources([str(folder / "missing.pdf"), str(folder)])
    failed = datawaeve.process_sources(KS_ID)

    assert failed == 0
    assert names(ingestion) == ["a.pdf", "b.PDF"]
    assert f"Invalid path or unsupported format: {folder / 'missing.pdf'}" in capsys.readouterr().out
