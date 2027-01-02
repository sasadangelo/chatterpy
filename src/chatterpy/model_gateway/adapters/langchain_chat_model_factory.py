# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Mapping
from dataclasses import replace

from chatterpy.core import LoggerManager
from chatterpy.model_gateway.adapters.factory import IGNORED_PARAMETERS, create_chat_model
from chatterpy.model_gateway.domain.model_settings import ModelSettings
from chatterpy.model_gateway.ports.chat_model import ChatModelPort
from chatterpy.model_gateway.ports.chat_model_factory import ModelUnavailableError


class LangChainChatModelFactoryAdapter:
    """ChatModelFactoryPort on the provider adapters: a model is created when first used, then kept."""

    def __init__(self, models: list[ModelSettings]) -> None:
        """
        Args:
            models: The available models, the default one first
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._models: list[ModelSettings] = list(models)
        self._cache: dict[tuple[str, str, frozenset[tuple[str, float | None]]], ChatModelPort] = {}

    def available_models(self) -> list[ModelSettings]:
        return list(self._models)

    def find(self, provider: str, model: str) -> ModelSettings:
        for settings in self._models:
            if (settings.provider, settings.model) == (provider, model):
                return settings
        raise ModelUnavailableError(
            f"The model {model} ({provider}) is not among the models of the configuration file."
        )

    def get(self, provider: str, model: str, parameters: Mapping[str, float | None]) -> ChatModelPort:
        settings: ModelSettings = self.find(provider, model)
        key = (provider, model, frozenset(parameters.items()))
        if key not in self._cache:
            self._cache[key] = self._create(settings, parameters)
        return self._cache[key]

    def ignored_parameters(self, provider: str) -> frozenset[str]:
        return IGNORED_PARAMETERS.get(provider, frozenset())

    def _create(self, settings: ModelSettings, parameters: Mapping[str, float | None]) -> ChatModelPort:
        # Without a value a parameter is left out: not every provider accepts an empty one
        merged: dict[str, object] = {
            name: value for name, value in {**settings.parameters, **parameters}.items() if value is not None
        }
        try:
            return create_chat_model(replace(settings, parameters=merged))
        except Exception as e:  # each provider's library has its own errors, e.g. for a missing API key
            self._logger.error(f"Chat model {settings.model} ({settings.provider}) cannot be set up: {e}")
            raise ModelUnavailableError(
                f"The model {settings.model} ({settings.provider}) cannot be set up: {e}"
            ) from e
