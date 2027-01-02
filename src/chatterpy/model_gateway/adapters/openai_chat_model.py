# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Any

from langchain_openai import ChatOpenAI

from chatterpy.core import LoggerManager
from chatterpy.model_gateway.adapters.langchain_chat_model import LangChainChatModelAdapter


# The API has no such parameters, and the client refuses a request that has them
OPENAI_IGNORED_PARAMETERS: frozenset[str] = frozenset({"context_size", "top_k"})


def translate_parameters(parameters: dict[str, Any]) -> dict[str, Any]:
    """
    Translate semantic config parameters into OpenAI parameters.

    `repeat_penalty` becomes `frequency_penalty`; the ignored parameters and those without a value are left out.
    """
    params: dict[str, Any] = {
        key: value for key, value in parameters.items() if value is not None and key not in OPENAI_IGNORED_PARAMETERS
    }
    if "repeat_penalty" in params:
        params["frequency_penalty"] = params.pop("repeat_penalty")
    return params


class OpenAIChatModelAdapter(LangChainChatModelAdapter):
    """
    ChatModelPort on any OpenAI-compatible server.

    For ChatGPT set the URL to https://api.openai.com/v1 and the model to e.g. gpt-4; the API key is read from
    OPENAI_API_KEY.
    """

    def __init__(self, model: str, base_url: str, parameters: dict[str, Any]) -> None:
        """
        Args:
            model: The model name
            base_url: The server URL, e.g. https://api.openai.com/v1 or http://localhost:11434/v1
            parameters: The model parameters from the settings, with Chatterpy's names
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._logger.info(f"OpenAI chat model: model={model} - url={base_url}")
        params: dict[str, Any] = translate_parameters(parameters)
        self._logger.info(f"OpenAI parameters: {params or '(none)'}")
        super().__init__(ChatOpenAI(model=model, base_url=base_url, **params))
