# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Model Gateway: the adapter of the configured provider, its parameters, messages and the embeddings URL."""

import pytest
from langchain_core.language_models import FakeListChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from chatterpy import bootstrap
from chatterpy.core import AppSettings, LogConfig, MemoryConfig, ModelConfig, ProtocolConfig, ProtocolName, RagConfig
from chatterpy.model_gateway.adapters import ollama_chat_model, openai_chat_model, watsonx_chat_model
from chatterpy.model_gateway.adapters.factory import create_chat_model, create_embedding_model
from chatterpy.model_gateway.adapters.langchain_chat_model import LangChainChatModelAdapter, to_langchain
from chatterpy.model_gateway.adapters.ollama_chat_model import OllamaChatModelAdapter
from chatterpy.model_gateway.adapters.ollama_embedding_model import OllamaEmbeddingModelAdapter
from chatterpy.model_gateway.adapters.openai_chat_model import OpenAIChatModelAdapter
from chatterpy.model_gateway.ports.chat_model import ChatMessage, ChatRole
from chatterpy.model_gateway.ports.chat_model_factory import ModelSettings

CHAT_URL = "https://api.openai.com/v1"
EMBEDDING_URL = "http://embeddings.local:11434"


def model(provider: str, api_url: str = "http://localhost:11434", **parameters: object) -> ModelSettings:
    return ModelSettings(provider=provider, api_url=api_url, model="some-model", parameters=parameters)


def protocol(name: ProtocolName, api_url: str = "http://localhost:11434") -> ProtocolConfig:
    return ProtocolConfig(name=name, api_url=api_url, model=ModelConfig(name="some-model"))


def test_ollama_chat_model() -> None:
    assert isinstance(create_chat_model(model("ollama")), OllamaChatModelAdapter)


def test_openai_chat_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    assert isinstance(create_chat_model(model("openai", CHAT_URL)), OpenAIChatModelAdapter)


def test_ollama_parameters_get_ollama_names() -> None:
    params = {"max_tokens": 500, "context_size": 8192, "temperature": 0.9, "top_k": None}

    translated = ollama_chat_model.translate_parameters(params, ollama_chat_model.OLLAMA_PARAM_MAP)

    assert translated == {"num_predict": 500, "num_ctx": 8192, "temperature": 0.9}


def test_openai_repeat_penalty_becomes_frequency_penalty() -> None:
    translated = openai_chat_model.translate_parameters({"repeat_penalty": 1.1, "temperature": 1, "top_p": None})

    assert translated == {"frequency_penalty": 1.1, "temperature": 1}


def test_openai_requests_have_no_parameter_the_api_does_not_know() -> None:
    translated = openai_chat_model.translate_parameters({"top_k": 40, "context_size": 8192, "max_tokens": 500})

    assert translated == {"max_tokens": 500}


def test_watsonx_parameters_get_the_names_of_its_chat_api() -> None:
    translated = watsonx_chat_model.translate_parameters(
        {"repeat_penalty": 1.1, "top_k": 40, "context_size": 8192, "max_tokens": 500, "top_p": None}
    )

    assert translated == {"repetition_penalty": 1.1, "max_tokens": 500}


def test_unsupported_embedding_provider_is_refused() -> None:
    with pytest.raises(ValueError, match="Unsupported embedding provider"):
        create_embedding_model(provider="openai", model="text-embedding-3-small", base_url=CHAT_URL)


def test_embeddings_use_their_own_url_not_the_chat_providers() -> None:
    # Chat on OpenAI, embeddings on a local Ollama: before step 0.5 the embeddings went to the OpenAI URL
    settings = AppSettings.model_construct(
        protocol=protocol(ProtocolName.OPENAI, CHAT_URL),
        system_message="",
        log=LogConfig(),
        datawave_log=LogConfig(),
        memory=MemoryConfig(),
        rag=RagConfig(embedding_api_url=EMBEDDING_URL),
    )

    embedding_model = bootstrap.build_embedding_model(settings)

    assert isinstance(embedding_model, OllamaEmbeddingModelAdapter)
    assert embedding_model.base_url == EMBEDDING_URL


def test_embedding_url_defaults_to_local_ollama() -> None:
    assert RagConfig().embedding_api_url == "http://localhost:11434"


def test_messages_are_converted_to_langchain() -> None:
    messages = [
        ChatMessage(ChatRole.SYSTEM, "sys"),
        ChatMessage(ChatRole.USER, "question"),
        ChatMessage(ChatRole.ASSISTANT, "answer"),
    ]

    assert to_langchain(messages) == [
        SystemMessage(content="sys"),
        HumanMessage(content="question"),
        AIMessage(content="answer"),
    ]


def test_answers_come_back_as_chat_messages_and_text_fragments() -> None:
    adapter = LangChainChatModelAdapter(FakeListChatModel(responses=["Hello", "Hi"]))
    question = [ChatMessage(ChatRole.USER, "hi")]

    assert adapter.invoke(question) == ChatMessage(ChatRole.ASSISTANT, "Hello")
    assert "".join(adapter.stream(question)) == "Hi"
