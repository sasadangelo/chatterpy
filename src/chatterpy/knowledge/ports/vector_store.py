# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Protocol

from chatterpy.knowledge.domain.scored_chunk import ScoredChunk


class VectorStorePort(Protocol):
    """
    Stores chunks of text as vectors, one collection per knowledge space, and finds those closest to a query.

    A collection is created the first time it is used.
    """

    def add_chunks(self, collection: str, chunks: list[str], source_id: str) -> None:
        """Embed and store chunks in a collection, each recording the ID of the source it comes from."""
        ...

    def search(self, collection: str, query: str, k: int) -> list[ScoredChunk]:
        """The k chunks of a collection closest in meaning to the query, each with its score, most similar first."""
        ...

    def delete_collection(self, collection: str) -> None:
        """Delete a collection and its chunks; nothing happens if it does not exist."""
        ...

    def close(self) -> None:
        """Release the connection to the store."""
        ...
