# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import uuid
from datetime import datetime, timezone


class KnowledgeSpace:
    """
    Represents a knowledge space for document storage and retrieval.

    Each knowledge space has its own vector collection in the database,
    ensuring that documents uploaded in one session are not shared with others.
    This provides isolation between different conversations and their associated documents.
    """

    def __init__(
        self,
        knowledge_space_id: str | None = None,
        name: str | None = None,
        vector_collection_name: str | None = None,
        embedding_provider: str | None = None,
        embedding_model: str | None = None,
        created_at: datetime | None = None,
    ) -> None:
        """
        Initialize a knowledge space.

        Args:
            knowledge_space_id: Optional unique identifier. If not provided, a new UUID will be generated
            name: Optional name for the knowledge space. Defaults to "Knowledge Space {id}"
            vector_collection_name: Optional collection name in the vector database.
                                   Defaults to "ks_{id}"
            embedding_provider: The embedding provider used (e.g., "openai", "ollama")
            embedding_model: The embedding model used (e.g., "text-embedding-3-small")
            created_at: Optional creation timestamp. Defaults to current UTC time
        """
        self._id: str = knowledge_space_id if knowledge_space_id else str(uuid.uuid4())
        self._name: str = name if name else f"Knowledge Space {self._id[:8]}"
        self._vector_collection_name: str = (
            vector_collection_name if vector_collection_name else f"ks_{self._id.replace('-', '_')}"
        )
        self._embedding_provider: str | None = embedding_provider
        self._embedding_model: str | None = embedding_model
        self._created_at: datetime = created_at if created_at else datetime.now(timezone.utc)

    @property
    def id(self) -> str:
        """Get the knowledge space ID."""
        return self._id

    @property
    def name(self) -> str:
        """Get the knowledge space name."""
        return self._name

    @property
    def vector_collection_name(self) -> str:
        """Get the vector collection name in the database."""
        return self._vector_collection_name

    @property
    def embedding_provider(self) -> str | None:
        """Get the embedding provider."""
        return self._embedding_provider

    @property
    def embedding_model(self) -> str | None:
        """Get the embedding model."""
        return self._embedding_model

    @property
    def created_at(self) -> datetime:
        """Get the creation timestamp."""
        return self._created_at

    def to_dict(self) -> dict:
        """
        Convert the knowledge space to a dictionary.

        Returns:
            Dictionary representation of the knowledge space
        """
        return {
            "id": self._id,
            "name": self._name,
            "vector_collection_name": self._vector_collection_name,
            "embedding_provider": self._embedding_provider,
            "embedding_model": self._embedding_model,
            "created_at": self._created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "KnowledgeSpace":
        """
        Create a knowledge space from a dictionary.

        Args:
            data: Dictionary containing knowledge space data

        Returns:
            A new KnowledgeSpace instance
        """
        created_at = None
        if "created_at" in data and data["created_at"]:
            created_at = datetime.fromisoformat(data["created_at"])

        return cls(
            knowledge_space_id=data.get("id"),
            name=data.get("name"),
            vector_collection_name=data.get("vector_collection_name"),
            embedding_provider=data.get("embedding_provider"),
            embedding_model=data.get("embedding_model"),
            created_at=created_at,
        )

    def __repr__(self) -> str:
        """String representation of the knowledge space."""
        return (
            f"KnowledgeSpace(id={self._id}, name={self._name}, "
            f"collection={self._vector_collection_name}, "
            f"provider={self._embedding_provider}, model={self._embedding_model})"
        )


# Made with Bob
