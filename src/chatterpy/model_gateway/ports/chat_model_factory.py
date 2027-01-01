# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Protocol

from chatterpy.model_gateway.domain.model_settings import ModelSettings
from chatterpy.model_gateway.ports.chat_model import ChatModelPort

# ModelSettings is part of the port's language: other contexts import it from here
__all__ = ["ChatModelFactoryPort", "ModelSettings", "ModelUnavailableError"]


class ModelUnavailableError(Exception):
    """A chat model cannot be used: it is not among the available ones, or it cannot be set up."""


class ChatModelFactoryPort(Protocol):
    """The chat models that can be used, each of them with the temperature a session asks for."""

    def available_models(self) -> list[ModelSettings]:
        """The models to choose from, the default one first."""
        ...

    def find(self, provider: str, model: str) -> ModelSettings:
        """
        The settings of an available model.

        Raises:
            ModelUnavailableError: If it is not among the available models
        """
        ...

    def get(self, provider: str, model: str, temperature: float | None) -> ChatModelPort:
        """
        The chat model to use, the same object for the same arguments.

        Args:
            provider: The provider of an available model
            model: The name of an available model
            temperature: Used instead of the one in the model's settings; None leaves it to the provider

        Raises:
            ModelUnavailableError: If it is not among the available models, or cannot be set up
        """
        ...
