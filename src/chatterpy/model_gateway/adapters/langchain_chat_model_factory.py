# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from dataclasses import replace

from chatterpy.core import LoggerManager
from chatterpy.model_gateway.adapters.factory import create_chat_model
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
        self._cache: dict[tuple[str, str, float | None], ChatModelPort] = {}

    def available_models(self) -> list[ModelSettings]:
        return list(self._models)

    def find(self, provider: str, model: str) -> ModelSettings:
        for settings in self._models:
            if (settings.provider, settings.model) == (provider, model):
                return settings
        raise ModelUnavailableError(
            f"The model {model} ({provider}) is not among the models of the configuration file."
        )

    def get(self, provider: str, model: str, temperature: float | None) -> ChatModelPort:
        settings: ModelSettings = self.find(provider, model)
        key = (provider, model, temperature)
        if key not in self._cache:
            self._cache[key] = self._create(settings, temperature)
        return self._cache[key]

    def _create(self, settings: ModelSettings, temperature: float | None) -> ChatModelPort:
        # Without a value the parameter is left out: not every provider accepts an empty one
        parameters: dict[str, object] = {k: v for k, v in settings.parameters.items() if k != "temperature"}
        if temperature is not None:
            parameters["temperature"] = temperature
        try:
            return create_chat_model(replace(settings, parameters=parameters))
        except Exception as e:  # each provider's library has its own errors, e.g. for a missing API key
            self._logger.error(f"Chat model {settings.model} ({settings.provider}) cannot be set up: {e}")
            raise ModelUnavailableError(
                f"The model {settings.model} ({settings.provider}) cannot be set up: {e}"
            ) from e
