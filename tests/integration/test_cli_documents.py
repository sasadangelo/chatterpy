# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The chat CLI's commands on documents, with a temporary database and Qdrant folder and the sample PDF."""

import importlib
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest
import yaml
from langchain_core.embeddings import DeterministicFakeEmbedding

from chatterpy import bootstrap
from tests.unit.fakes import WordSplitter

SAMPLE = Path(__file__).resolve().parents[2] / "pdfs" / "Xenobi-Amilen.pdf"
APP = "chatterpy.interfaces.cli.app"


@pytest.fixture
def cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """The CLI module, which builds its services when imported, with no model and no tokenizer to download."""
    config = yaml.safe_load((bootstrap.PROJECT_ROOT / "config.yaml").read_text())
    config["log"]["file"] = None
    config["database"]["url"] = f"sqlite:///{tmp_path / 'chatterpy.db'}"
    config["rag"]["qdrant_path"] = str(tmp_path / "qdrant")
    (tmp_path / "config.yaml").write_text(yaml.safe_dump(config))
    monkeypatch.setenv(bootstrap.CONFIG_ENV_VAR, str(tmp_path / "config.yaml"))
    monkeypatch.setattr(bootstrap, "build_embedding_model", lambda _: DeterministicFakeEmbedding(size=768))
    monkeypatch.setattr(bootstrap, "TokenTextSplitterAdapter", lambda **_: WordSplitter())
    monkeypatch.delitem(sys.modules, APP, raising=False)

    app = importlib.import_module(APP)
    yield app

    app.services.knowledge.retrieval.close()
    sys.modules.pop(APP, None)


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
