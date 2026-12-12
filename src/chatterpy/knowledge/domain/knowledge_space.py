# -----------------------------------------------------------------------------
# Copyright (c) 2025 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Knowledge domain: KnowledgeSpace."""

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class Embedding:
    """How the chunks of a knowledge space are turned into vectors: all of them with the same settings."""

    provider: str
    model: str
    vector_size: int
    distance_function: str


class KnowledgeSpace:
    """
    The documents of one session, stored as chunks in their own collection of the vector store.

    Its ID is its session's ID, so documents are never shared between sessions. It records the embedding settings its
    collection was created with: chunks embedded with another model cannot be searched with this one.
    """

    def __init__(
        self,
        knowledge_space_id: str,
        embedding: Embedding,
        name: str | None = None,
        vector_collection_name: str | None = None,
        created_at: datetime | None = None,
    ) -> None:
        """
        Args:
            knowledge_space_id: The knowledge space ID, equal to its session's ID
            embedding: The embedding settings of its collection
            name: Defaults to "Knowledge Space" and the first 8 characters of the ID
            vector_collection_name: Its collection in the vector store; defaults to "ks_" and the ID
            created_at: Defaults to now, in UTC
        """
        self._id: str = knowledge_space_id
        self._embedding: Embedding = embedding
        self._name: str = name if name else f"Knowledge Space {knowledge_space_id[:8]}"
        self._vector_collection_name: str = (
            vector_collection_name if vector_collection_name else f"ks_{knowledge_space_id.replace('-', '_')}"
        )
        self._created_at: datetime = created_at if created_at else datetime.now(UTC)

    @property
    def id(self) -> str:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @property
    def vector_collection_name(self) -> str:
        return self._vector_collection_name

    @property
    def embedding(self) -> Embedding:
        return self._embedding

    @property
    def created_at(self) -> datetime:
        return self._created_at

    def __repr__(self) -> str:
        return (
            f"KnowledgeSpace(id={self._id}, name={self._name}, collection={self._vector_collection_name}, "
            f"embedding={self._embedding})"
        )
