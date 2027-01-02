# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The chat CLI and the GUI on a temporary database and Qdrant folder, shared by the tests of the interfaces."""

import importlib
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest
import yaml
from langchain_core.embeddings import DeterministicFakeEmbedding
from streamlit.testing.v1 import AppTest

from chatterpy import bootstrap
from tests.unit.fakes import WordSplitter

APP = "chatterpy.interfaces.cli.app"
GUI_SCRIPT = bootstrap.PROJECT_ROOT / "src/chatterpy/interfaces/streamlit/app.py"


@pytest.fixture
def config_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The configuration file of the interfaces under test, with two models and no model or tokenizer to download."""
    config = yaml.safe_load((bootstrap.PROJECT_ROOT / "config.yaml").read_text())
    config["log"]["file"] = None
    config["database"]["url"] = f"sqlite:///{tmp_path / 'chatterpy.db'}"
    config["rag"]["qdrant_path"] = str(tmp_path / "qdrant")
    other_model = {"name": "mistral:latest", "parameters": {"temperature": 0.3}}
    config["models"] = [{"name": "ollama", "api_url": "http://localhost:11434", "model": other_model}]
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config))
    monkeypatch.setenv(bootstrap.CONFIG_ENV_VAR, str(path))
    monkeypatch.setattr(bootstrap, "build_embedding_model", lambda _: DeterministicFakeEmbedding(size=768))
    monkeypatch.setattr(bootstrap, "TokenTextSplitterAdapter", lambda **_: WordSplitter())
    return path


@pytest.fixture
def cli(config_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """The CLI module, which builds its services when imported."""
    monkeypatch.delitem(sys.modules, APP, raising=False)

    app = importlib.import_module(APP)
    yield app

    app.services.knowledge.retrieval.close()
    sys.modules.pop(APP, None)


@pytest.fixture
def gui(config_path: Path) -> Iterator[AppTest]:
    """A browser tab on the GUI, already opened; it shares the database with the `cli` fixture."""
    tab = AppTest.from_file(str(GUI_SCRIPT), default_timeout=30).run()
    yield tab
    tab.session_state.services.knowledge.retrieval.close()
