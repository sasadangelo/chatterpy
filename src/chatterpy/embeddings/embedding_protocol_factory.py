# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from chatterpy.core import RagConfig
from chatterpy.embeddings.embedding_protocol import EmbeddingProtocol, OllamaEmbeddingProtocol


class EmbeddingProtocolFactory:
    protocols: dict[str, type[OllamaEmbeddingProtocol]] = {
        "ollama": OllamaEmbeddingProtocol,
    }

    # The single provider instance
    _instance: EmbeddingProtocol | None = None

    @classmethod
    def get_embedding_protocol(cls, config: RagConfig, api_url: str) -> EmbeddingProtocol:
        """
        Return the embedding protocol of the process, creating it on first use.

        Args:
            config: The RAG settings (embedding provider and model)
            api_url: The URL of the embedding provider
        """
        # If the instance already exists, return it
        if cls._instance is not None:
            return cls._instance

        # Otherwise, create it
        protocol_name: str = config.embedding_protocol
        protocol_class: type[OllamaEmbeddingProtocol] | None = cls.protocols.get(protocol_name)
        if not protocol_class:
            raise ValueError(f"Unsupported protocol: {protocol_name}")
        cls._instance = protocol_class(model_name=config.embedding_model, api_url=api_url)
        return cls._instance
