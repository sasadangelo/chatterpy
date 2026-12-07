# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from chatterpy.core import chatterpy_config
from chatterpy.databases.qdrant_db import QdrantDatabase
from chatterpy.embeddings import EmbeddingProtocol, EmbeddingProtocolFactory
from chatterpy.rag.knowledge_space import KnowledgeSpace


class RAG:
    """
    RAG (Retrieval Augmented Generation) handler.

    Manages the retrieval of relevant context from the vector database
    to augment LLM responses with domain-specific knowledge.
    Each RAG instance is associated with a specific knowledge space,
    ensuring document isolation between different sessions.
    """

    def __init__(self, knowledge_space: KnowledgeSpace | None = None) -> None:
        """
        Initialize RAG with a knowledge space.

        Args:
            knowledge_space: Optional knowledge space for this RAG instance.
                           If not provided, uses default collection from config.
        """
        self.rag_enabled: bool = chatterpy_config.rag.enabled
        self.knowledge_space: KnowledgeSpace | None = knowledge_space

        embedding_protocol: EmbeddingProtocol = EmbeddingProtocolFactory.get_embedding_protocol()

        # Use knowledge space collection name if available, otherwise use default
        collection_name = knowledge_space.vector_collection_name if knowledge_space else None

        self.db: QdrantDatabase | None = (
            QdrantDatabase(embeddings=embedding_protocol.embeddings, collection_name=collection_name)
            if self.rag_enabled
            else None
        )

    def is_enabled(self) -> bool:
        """Check if RAG is enabled."""
        return self.rag_enabled

    def get_context(self, user_message: str) -> list[str] | None:
        """
        Retrieve relevant context for a user message.

        Args:
            user_message: The user's question/message

        Returns:
            List of relevant text chunks or None if RAG is disabled or no results
        """
        return self.db.get_context(user_message) if self.rag_enabled and self.db else None

    def get_knowledge_space(self) -> KnowledgeSpace | None:
        """
        Get the knowledge space associated with this RAG instance.

        Returns:
            The KnowledgeSpace object or None if not set
        """
        return self.knowledge_space
