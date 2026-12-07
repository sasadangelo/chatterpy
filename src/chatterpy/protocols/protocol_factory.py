# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Any

from chatterpy.core import LoggerManager, ProtocolConfig, ProtocolName
from chatterpy.protocols.ollama_protocol import OllamaProtocol
from chatterpy.protocols.openai_protocol import OpenAIProtocol
from chatterpy.protocols.protocol import LLMProtocol
from chatterpy.protocols.watsonx_protocol import WatsonXProtocol


class LLMProtocolFactory:
    _logger = LoggerManager.get_logger(name=__name__)
    protocols: dict[ProtocolName, Any] = {
        ProtocolName.OLLAMA: OllamaProtocol,
        ProtocolName.OPENAI: OpenAIProtocol,
        ProtocolName.WATSONX: WatsonXProtocol,
    }

    @classmethod
    def get_protocol(cls, config: ProtocolConfig) -> LLMProtocol:
        protocol_name: ProtocolName = config.name
        cls._logger.info(f"Protocol name: {protocol_name}")
        protocol_class: Any | None = cls.protocols.get(protocol_name)
        if not protocol_class:
            raise ValueError(f"Unsupported provider: {protocol_name}")
        return protocol_class(config)
