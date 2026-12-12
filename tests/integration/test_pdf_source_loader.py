# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""PdfSourceLoaderAdapter on the sample PDF of the repository."""

from pathlib import Path

from chatterpy.knowledge.adapters.pdf_source_loader import PdfSourceLoaderAdapter

SAMPLE = Path(__file__).resolve().parents[2] / "pdfs" / "Xenobi-Amilen.pdf"


def test_file_and_upload_give_the_same_text() -> None:
    loader = PdfSourceLoaderAdapter()

    from_file = loader.load(str(SAMPLE))
    from_upload = loader.load("upload.pdf", content=SAMPLE.read_bytes())

    assert "Xenobi" in from_file
    assert from_upload == from_file


def test_missing_path_or_folder_gives_no_text(tmp_path: Path) -> None:
    loader = PdfSourceLoaderAdapter()

    assert loader.load(str(tmp_path / "missing.pdf")) == ""
    assert loader.load(str(SAMPLE.parent)) == ""  # folders are expanded into files by DataWaeve
