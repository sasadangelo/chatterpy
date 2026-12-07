# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""PdfSourceLoaderAdapter on the sample PDF of the repository."""

from pathlib import Path

from chatterpy.knowledge.adapters.pdf_source_loader import PdfSourceLoaderAdapter
from chatterpy.knowledge.domain.source import Source, SourceKind

SAMPLE = Path(__file__).resolve().parents[2] / "pdfs" / "Xenobi-Amilen.pdf"


def test_file_folder_and_upload_give_the_same_text(tmp_path: Path) -> None:
    loader = PdfSourceLoaderAdapter()

    from_file = loader.load(Source(SourceKind.PDF, str(SAMPLE)))
    from_folder = loader.load(Source(SourceKind.PDF, str(SAMPLE.parent)))
    from_upload = loader.load(Source(SourceKind.PDF, "upload.pdf", content=SAMPLE.read_bytes()))

    assert "Xenobi" in from_file
    assert from_folder == from_file == from_upload


def test_missing_path_gives_no_text(tmp_path: Path) -> None:
    assert PdfSourceLoaderAdapter().load(Source(SourceKind.PDF, str(tmp_path / "missing.pdf"))) == ""
