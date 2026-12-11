# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from langchain_community.embeddings import OllamaEmbeddings

from chatterpy.core import LoggerManager


class OllamaEmbeddingModelAdapter:
    """EmbeddingModelPort on an Ollama server."""

    def __init__(self, model: str, base_url: str) -> None:
        """
        Args:
            model: The Ollama model name, e.g. llama3.1:latest
            base_url: The Ollama server URL, which need not be the chat provider's
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._logger.info(f"Ollama embedding model: model={model} - url={base_url}")
        self.model: str = model
        self.base_url: str = base_url
        self._embeddings = OllamaEmbeddings(model=model, base_url=base_url)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embeddings.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._embeddings.embed_query(text)
