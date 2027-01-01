# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Loading the configuration: only the composition root chooses and reads the file."""

from pathlib import Path

import pytest

from chatterpy import bootstrap
from chatterpy.core import AppSettings, MemoryType, ProtocolName, RagConfig, load_settings

MINIMAL_CONFIG = """
protocol:
  name: ollama
  api_url: http://localhost:11434
  model:
    name: llama3.1:latest
system_message: Be brief.
log:
  level: INFO
datawave_log:
  level: DEBUG
memory:
  chat_history: window
  chat_history_window: 3
rag:
  enabled: true
  top_k_chunks: 5
"""


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    path = tmp_path / "config.yaml"
    path.write_text(MINIMAL_CONFIG)
    return path


def test_settings_are_read_from_the_given_file(config_path: Path) -> None:
    settings: AppSettings = load_settings(config_path)

    assert settings.protocol.name is ProtocolName.OLLAMA
    assert settings.system_message == "Be brief."
    assert settings.memory.chat_history is MemoryType.WINDOW
    assert settings.memory.chat_history_window == 3
    assert settings.rag.enabled is True
    assert settings.rag.top_k_chunks == 5
    assert settings.rag.document_chunk_size == 100  # default for a value the file leaves out


def test_minimum_relevance_score_is_unset_unless_the_file_sets_it(config_path: Path) -> None:
    assert load_settings(config_path).rag.min_relevance_score is None

    config_path.write_text(MINIMAL_CONFIG + "  min_relevance_score: 0.4\n")

    assert load_settings(config_path).rag.min_relevance_score == 0.4


def test_the_configuration_file_of_the_project_sets_a_minimum_relevance_score() -> None:
    assert load_settings(bootstrap.PROJECT_ROOT / "config.yaml").rag.min_relevance_score is not None


def test_missing_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_settings(tmp_path / "missing.yaml")


def test_default_config_file_is_in_the_project_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(bootstrap.CONFIG_ENV_VAR, raising=False)

    assert bootstrap.config_file() == bootstrap.PROJECT_ROOT / "config.yaml"
    assert (bootstrap.PROJECT_ROOT / "pyproject.toml").is_file()


def test_environment_variable_chooses_another_file(monkeypatch: pytest.MonkeyPatch, config_path: Path) -> None:
    monkeypatch.setenv(bootstrap.CONFIG_ENV_VAR, str(config_path))

    assert bootstrap.config_file() == config_path


def test_rag_is_enabled_by_default() -> None:
    assert RagConfig().enabled is True
