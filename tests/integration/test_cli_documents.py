# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The chat CLI's commands on documents, with a temporary database and Qdrant folder and the sample PDF."""

from pathlib import Path
from types import ModuleType

import pytest

SAMPLE = Path(__file__).resolve().parents[2] / "pdfs" / "Xenobi-Amilen.pdf"


def test_add_then_list_the_documents_of_the_session(cli: ModuleType, capsys: pytest.CaptureFixture[str]) -> None:
    cli.handle_command("/sources")
    assert "/add" in capsys.readouterr().out

    cli.handle_command(f"/add {SAMPLE}")  # the letter case of the path is kept
    assert "chunks from 'Xenobi-Amilen.pdf' into this session." in capsys.readouterr().out

    cli.handle_command(f"/ADD {SAMPLE.parent}")
    assert "✗ 'Xenobi-Amilen.pdf' is already in this session." in capsys.readouterr().out

    cli.handle_command("/sources")
    assert "Documents (1):\n  Xenobi-Amilen.pdf (pdf, " in capsys.readouterr().out


def test_a_document_is_added_to_the_selected_session_only(cli: ModuleType, capsys: pytest.CaptureFixture[str]) -> None:
    cli.handle_command(f"/add {SAMPLE}")
    cli.handle_command("/new")
    capsys.readouterr()

    cli.handle_command("/sources")

    assert "Documents (0):" in capsys.readouterr().out


def test_add_without_a_location_shows_how_to_use_it(cli: ModuleType, capsys: pytest.CaptureFixture[str]) -> None:
    cli.handle_command("/add")

    assert "Usage: /add" in capsys.readouterr().out
