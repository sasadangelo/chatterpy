# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The chat CLI on a temporary database and Qdrant folder, shared by the tests of its commands."""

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

APP = "chatterpy.interfaces.cli.app"


@pytest.fixture
def cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """The CLI module, which builds its services when imported, with no model and no tokenizer to download."""
    config = yaml.safe_load((bootstrap.PROJECT_ROOT / "config.yaml").read_text())
    config["log"]["file"] = None
    config["database"]["url"] = f"sqlite:///{tmp_path / 'chatterpy.db'}"
    config["rag"]["qdrant_path"] = str(tmp_path / "qdrant")
    other_model = {"name": "mistral:latest", "parameters": {"temperature": 0.3}}
    config["models"] = [{"name": "ollama", "api_url": "http://localhost:11434", "model": other_model}]
    (tmp_path / "config.yaml").write_text(yaml.safe_dump(config))
    monkeypatch.setenv(bootstrap.CONFIG_ENV_VAR, str(tmp_path / "config.yaml"))
    monkeypatch.setattr(bootstrap, "build_embedding_model", lambda _: DeterministicFakeEmbedding(size=768))
    monkeypatch.setattr(bootstrap, "TokenTextSplitterAdapter", lambda **_: WordSplitter())
    monkeypatch.delitem(sys.modules, APP, raising=False)

    app = importlib.import_module(APP)
    yield app

    app.services.knowledge.retrieval.close()
    sys.modules.pop(APP, None)
