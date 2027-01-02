# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Build the adapter of the provider named in the settings."""

from chatterpy.core import ProtocolName
from chatterpy.model_gateway.adapters.ollama_chat_model import OllamaChatModelAdapter
from chatterpy.model_gateway.adapters.ollama_embedding_model import OllamaEmbeddingModelAdapter
from chatterpy.model_gateway.adapters.openai_chat_model import OPENAI_IGNORED_PARAMETERS, OpenAIChatModelAdapter
from chatterpy.model_gateway.adapters.watsonx_chat_model import WATSONX_IGNORED_PARAMETERS, WatsonxChatModelAdapter
from chatterpy.model_gateway.domain.model_settings import ModelSettings
from chatterpy.model_gateway.ports.chat_model import ChatModelPort
from chatterpy.model_gateway.ports.embedding_model import EmbeddingModelPort

EMBEDDING_PROVIDERS: tuple[str, ...] = ("ollama",)

# The parameters each provider has no equivalent for; Ollama has one for all of them
IGNORED_PARAMETERS: dict[str, frozenset[str]] = {
    ProtocolName.OPENAI.value: OPENAI_IGNORED_PARAMETERS,
    ProtocolName.WATSONX.value: WATSONX_IGNORED_PARAMETERS,
}


def create_chat_model(settings: ModelSettings) -> ChatModelPort:
    """
    The chat model of the provider named in the settings.

    Raises:
        ValueError: If the provider is not supported
    """
    parameters = dict(settings.parameters)
    match settings.provider:
        case ProtocolName.OLLAMA:
            return OllamaChatModelAdapter(model=settings.model, base_url=settings.api_url, parameters=parameters)
        case ProtocolName.OPENAI:
            return OpenAIChatModelAdapter(model=settings.model, base_url=settings.api_url, parameters=parameters)
        case ProtocolName.WATSONX:
            return WatsonxChatModelAdapter(
                model=settings.model, url=settings.api_url, project_id=settings.project_id, parameters=parameters
            )
    raise ValueError(f"Unsupported provider: {settings.provider}")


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
