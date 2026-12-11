# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Protocol


class EmbeddingModelPort(Protocol):
    """An embedding model of any provider: turns text into vectors."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """One vector per text, to store."""
        ...

    def embed_query(self, text: str) -> list[float]:
        """The vector of a query, to search with."""
        ...
