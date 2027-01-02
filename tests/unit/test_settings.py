# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Loading the configuration: only the composition root chooses and reads the file."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from chatterpy import bootstrap
from chatterpy.conversation.domain.decoding_parameters import DecodingParameters
from chatterpy.conversation.domain.session_settings import SessionSettings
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


MODELS = """
models:
  - name: ollama
    api_url: http://localhost:11434
    model:
      name: llama3.1:latest
      parameters:
        temperature: 0.1
  - name: openai
    api_url: http://localhost:8000/v1
    model:
      name: mistral
      parameters:
        temperature: 0.3
        context_size: 4096
"""


def test_without_a_list_of_models_there_is_only_the_default_one(config_path: Path) -> None:
    [model] = bootstrap.available_models(load_settings(config_path))

    assert (model.provider, model.model, model.parameters) == ("ollama", "llama3.1:latest", {})


def test_the_default_model_comes_first_and_is_the_one_of_protocol_even_if_listed(config_path: Path) -> None:
    config_path.write_text(MINIMAL_CONFIG + MODELS)

    default, other = bootstrap.available_models(load_settings(config_path))

    assert (default.provider, default.model, default.parameters) == ("ollama", "llama3.1:latest", {})
    assert (other.provider, other.model, other.api_url) == ("openai", "mistral", "http://localhost:8000/v1")
    assert other.parameters == {"temperature": 0.3, "context_size": 4096}


def test_a_model_listed_twice_is_refused(config_path: Path) -> None:
    entries = MODELS.replace("models:\n", "")
    config_path.write_text(MINIMAL_CONFIG + MODELS + entries.lstrip("\n"))

    with pytest.raises(ValidationError, match="llama3.1:latest \\(ollama\\) is listed twice"):
        load_settings(config_path)


def test_new_sessions_get_the_defaults_of_the_file(config_path: Path) -> None:
    config_path.write_text(MINIMAL_CONFIG.replace("enabled: true", "enabled: false"))

    # RAG disabled for every session is not copied: enabling it again must give every session its documents back
    assert bootstrap.default_session_settings(load_settings(config_path)) == SessionSettings(
        provider="ollama",
        model="llama3.1:latest",
        parameters=DecodingParameters(),
        system_message="Be brief.",
        rag_enabled=True,
    )


def with_parameters(parameters: str) -> str:
    name = "    name: llama3.1:latest\n"
    return MINIMAL_CONFIG.replace(name, f"{name}    parameters: {parameters}\n")


def test_new_sessions_get_the_decoding_parameters_of_the_file(config_path: Path) -> None:
    config_path.write_text(with_parameters("{temperature: 0.9, max_tokens: 500, context_size: 8192, seed: 7}"))

    settings = bootstrap.default_session_settings(load_settings(config_path))

    assert settings.parameters == DecodingParameters(temperature=0.9, max_tokens=500, context_size=8192)


def test_a_wrong_decoding_parameter_of_the_default_model_is_refused(config_path: Path) -> None:
    config_path.write_text(with_parameters("{top_p: 90}"))

    with pytest.raises(ValueError, match="top_p must be a number between 0 and 1, not 90"):
        bootstrap.default_session_settings(load_settings(config_path))
