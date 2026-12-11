# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Build the adapter of the provider named in the settings. Called by the composition root only."""

from chatterpy.core import ProtocolConfig, ProtocolName
from chatterpy.model_gateway.adapters.ollama_chat_model import OllamaChatModelAdapter
from chatterpy.model_gateway.adapters.ollama_embedding_model import OllamaEmbeddingModelAdapter
from chatterpy.model_gateway.adapters.openai_chat_model import OpenAIChatModelAdapter
from chatterpy.model_gateway.adapters.watsonx_chat_model import WatsonxChatModelAdapter
from chatterpy.model_gateway.ports.chat_model import ChatModelPort
from chatterpy.model_gateway.ports.embedding_model import EmbeddingModelPort

EMBEDDING_PROVIDERS: tuple[str, ...] = ("ollama",)


def create_chat_model(config: ProtocolConfig) -> ChatModelPort:
    """
    The chat model of the provider named in the settings.

    Raises:
        ValueError: If the provider is not supported
    """
    parameters = dict(config.model.parameters)
    match config.name:
        case ProtocolName.OLLAMA:
            return OllamaChatModelAdapter(model=config.model.name, base_url=config.api_url, parameters=parameters)
        case ProtocolName.OPENAI:
            return OpenAIChatModelAdapter(model=config.model.name, base_url=config.api_url, parameters=parameters)
        case ProtocolName.WATSONX:
            return WatsonxChatModelAdapter(
                model=config.model.name, url=config.api_url, project_id=config.project_id, parameters=parameters
            )
    raise ValueError(f"Unsupported provider: {config.name}")


def create_embedding_model(provider: str, model: str, base_url: str) -> EmbeddingModelPort:
    """
    The embedding model of the given provider.

    Args:
        provider: The embedding provider; only "ollama" is supported
        model: The model name
        base_url: The provider's URL

    Raises:
        ValueError: If the provider is not supported
    """
    if provider == "ollama":
        return OllamaEmbeddingModelAdapter(model=model, base_url=base_url)
    raise ValueError(f"Unsupported embedding provider: {provider} (supported: {', '.join(EMBEDDING_PROVIDERS)})")
