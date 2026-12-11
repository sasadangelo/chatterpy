# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Iterator
from typing import Any

from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_ibm import ChatWatsonx

from chatterpy.core import LoggerManager


class WatsonxChatModelAdapter:
    """ChatModelPort on IBM watsonx.ai. The API key is read from WATSONX_APIKEY."""

    def __init__(self, model: str, url: str, project_id: str | None, parameters: dict[str, Any]) -> None:
        """
        Args:
            model: The model ID, e.g. ibm/granite-4-h-small
            url: The watsonx.ai regional URL
            project_id: The watsonx.ai project the requests are made for
            parameters: The model parameters from the settings, passed to watsonx unchanged
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._logger.info(f"watsonx chat model: model={model} - url={url}")
        params: dict[str, Any] = dict(parameters)
        self._logger.info(f"watsonx parameters: {params or '(none)'}")
        self._model = ChatWatsonx(
            model_id=model,
            # ChatWatsonx declares the URL as SecretStr but accepts a str; a URL is not a secret.
            url=url,  # type: ignore[arg-type]
            project_id=project_id,
            params=params,
        )

    def invoke(self, messages: list[BaseMessage]) -> AIMessage:
        return self._model.invoke(input=messages)

    def stream(self, messages: list[BaseMessage]) -> Iterator[AIMessageChunk]:
        return self._model.stream(input=messages)
