# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Any

from langchain_ollama import ChatOllama

from chatterpy.core import LoggerManager
from chatterpy.model_gateway.adapters.langchain_chat_model import LangChainChatModelAdapter

# Parameter names in config.yaml that Ollama calls differently
OLLAMA_PARAM_MAP: dict[str, str] = {
    "max_tokens": "num_predict",
    "context_size": "num_ctx",
}


def translate_parameters(parameters: dict[str, Any], mapping: dict[str, str]) -> dict[str, Any]:
    """
    Translate semantic config parameters into Ollama-specific parameters.

    Unknown parameters are passed through unchanged; parameters without a value are left out.
    """
    return {mapping.get(key, key): value for key, value in parameters.items() if value is not None}


class OllamaChatModelAdapter(LangChainChatModelAdapter):
    """ChatModelPort on an Ollama server."""

    def __init__(self, model: str, base_url: str, parameters: dict[str, Any]) -> None:
        """
        Args:
            model: The Ollama model name, e.g. llama3.1:latest
            base_url: The Ollama server URL
            parameters: The model parameters from the settings, with Chatterpy's names
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._logger.info(f"Ollama chat model: model={model} - url={base_url}")
        params: dict[str, Any] = translate_parameters(parameters=parameters, mapping=OLLAMA_PARAM_MAP)
        self._logger.info(f"Ollama parameters: {params or '(none)'}")
        super().__init__(ChatOllama(model=model, base_url=base_url, **params))
