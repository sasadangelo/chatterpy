# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Any

from langchain_ibm import ChatWatsonx

from chatterpy.core import LoggerManager
from chatterpy.model_gateway.adapters.langchain_chat_model import LangChainChatModelAdapter


# The chat API of watsonx.ai has no such parameters
WATSONX_IGNORED_PARAMETERS: frozenset[str] = frozenset({"context_size", "top_k"})


def translate_parameters(parameters: dict[str, Any]) -> dict[str, Any]:
    """
    Translate semantic config parameters into watsonx.ai parameters.

    `repeat_penalty` becomes `repetition_penalty`; the ignored parameters and those without a value are left out.
    """
    params: dict[str, Any] = {
        key: value for key, value in parameters.items() if value is not None and key not in WATSONX_IGNORED_PARAMETERS
    }
    if "repeat_penalty" in params:
        params["repetition_penalty"] = params.pop("repeat_penalty")
    return params


class WatsonxChatModelAdapter(LangChainChatModelAdapter):
    """ChatModelPort on IBM watsonx.ai. The API key is read from WATSONX_APIKEY."""

    def __init__(self, model: str, url: str, project_id: str | None, parameters: dict[str, Any]) -> None:
        """
        Args:
            model: The model ID, e.g. ibm/granite-4-h-small
            url: The watsonx.ai regional URL
            project_id: The watsonx.ai project the requests are made for
            parameters: The model parameters from the settings, with Chatterpy's names
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._logger.info(f"watsonx chat model: model={model} - url={url}")
        params: dict[str, Any] = translate_parameters(parameters)
        self._logger.info(f"watsonx parameters: {params or '(none)'}")
        super().__init__(
            ChatWatsonx(
                model_id=model,
                # ChatWatsonx declares the URL as SecretStr but accepts a str; a URL is not a secret.
                url=url,  # type: ignore[arg-type]
                project_id=project_id,
                params=params,
            )
        )
