# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""LangChainChatModelFactoryAdapter: the available models, created once for the same parameters. No model is called."""

from typing import Any

import pytest

from chatterpy.model_gateway.adapters import langchain_chat_model_factory
from chatterpy.model_gateway.adapters.langchain_chat_model_factory import LangChainChatModelFactoryAdapter
from chatterpy.model_gateway.ports.chat_model_factory import ModelSettings, ModelUnavailableError
from tests.unit.fakes import FakeChatModel

LLAMA = ModelSettings("ollama", "http://localhost:11434", "llama3.1", {"temperature": 0.9, "top_k": 40, "seed": 7})
GPT = ModelSettings("openai", "https://api.openai.com/v1", "gpt-4")


@pytest.fixture
def created(monkeypatch: pytest.MonkeyPatch) -> list[ModelSettings]:
    """The settings each model was created with."""
    created: list[ModelSettings] = []

    def create(settings: ModelSettings) -> Any:
        created.append(settings)
        return FakeChatModel([])

    monkeypatch.setattr(langchain_chat_model_factory, "create_chat_model", create)
    return created


def test_a_model_is_created_once_for_the_same_parameters(created: list[ModelSettings]) -> None:
    factory = LangChainChatModelFactoryAdapter([LLAMA, GPT])

    first = factory.get("ollama", "llama3.1", {"temperature": 0.9, "top_k": 40})

    assert factory.get("ollama", "llama3.1", {"top_k": 40, "temperature": 0.9}) is first
    assert factory.get("ollama", "llama3.1", {"temperature": 0.9, "top_k": 20}) is not first
    assert factory.get("openai", "gpt-4", {"temperature": 0.9, "top_k": 40}) is not first
    assert len(created) == 3


def test_the_parameters_asked_for_replace_the_configured_ones(created: list[ModelSettings]) -> None:
    factory = LangChainChatModelFactoryAdapter([LLAMA])

    factory.get("ollama", "llama3.1", {"temperature": 0.2, "top_k": None, "context_size": 4096})
    factory.get("ollama", "llama3.1", {"temperature": None, "top_k": 40, "context_size": None})

    # without a value a parameter is left to the provider; one that is not asked for, the seed, stays as configured
    assert [settings.parameters for settings in created] == [
        {"temperature": 0.2, "context_size": 4096, "seed": 7},
        {"top_k": 40, "seed": 7},
    ]
    assert LLAMA.parameters == {"temperature": 0.9, "top_k": 40, "seed": 7}


def test_a_model_that_is_not_listed_is_unavailable(created: list[ModelSettings]) -> None:
    factory = LangChainChatModelFactoryAdapter([LLAMA])

    with pytest.raises(ModelUnavailableError, match="llama3.1 \\(openai\\) is not among the models"):
        factory.get("openai", "llama3.1", {})

    assert created == []


def test_a_model_that_cannot_be_set_up_is_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    factory = LangChainChatModelFactoryAdapter([GPT])

    with pytest.raises(ModelUnavailableError, match="gpt-4 \\(openai\\) cannot be set up: .*OPENAI_API_KEY"):
        factory.get("openai", "gpt-4", {})


def test_the_parameters_a_provider_does_not_have() -> None:
    factory = LangChainChatModelFactoryAdapter([LLAMA])

    assert factory.ignored_parameters("ollama") == frozenset()
    assert factory.ignored_parameters("openai") == {"top_k", "context_size"}
    assert factory.ignored_parameters("watsonx") == {"top_k", "context_size"}
