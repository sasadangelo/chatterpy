# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Callable

from chatterpy.core import LoggerManager
from chatterpy.databases.qdrant_db import QdrantDatabase
from chatterpy.knowledge.domain.knowledge_space import KnowledgeSpace


class RetrievalService:
    """
    Knowledge spaces and retrieval (RAG: Retrieval Augmented Generation).

    Keeps the knowledge spaces created for sessions, opens each one's vector collection on first use, and finds the
    chunks relevant to a question. Each knowledge space has its own collection, so documents are isolated between
    sessions. Implements the Conversation context's `RetrievalPort`.
    """

    def __init__(
        self,
        enabled: bool,
        embedding_provider: str,
        embedding_model: str,
        open_collection: Callable[[str], QdrantDatabase],
    ) -> None:
        """
        Args:
            enabled: Whether answers use retrieved context and documents can be added from the chat
            embedding_provider: Recorded in each new knowledge space
            embedding_model: Recorded in each new knowledge space
            open_collection: Opens the vector collection with the given name
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._enabled: bool = enabled
        self._embedding_provider: str = embedding_provider
        self._embedding_model: str = embedding_model
        self._open_collection: Callable[[str], QdrantDatabase] = open_collection
        self._knowledge_spaces: dict[str, KnowledgeSpace] = {}
        # Open collections, per knowledge space
        self._databases: dict[str, QdrantDatabase] = {}

    def is_enabled(self) -> bool:
        """Whether answers use retrieved context and documents can be added from the chat."""
        return self._enabled

    def create_knowledge_space(self, knowledge_space_id: str) -> None:
        """
        Create the knowledge space of a new session. Its collection is opened only when first used.

        Args:
            knowledge_space_id: The knowledge space ID, equal to the session ID
        """
        knowledge_space = KnowledgeSpace(
            knowledge_space_id=knowledge_space_id,
            embedding_provider=self._embedding_provider,
            embedding_model=self._embedding_model,
        )
        self._knowledge_spaces[knowledge_space.id] = knowledge_space
        self._logger.info(f"Knowledge space created: {knowledge_space.id}")

    def get_knowledge_space(self, knowledge_space_id: str) -> KnowledgeSpace | None:
        """The knowledge space with this ID, if it was created in this process."""
        return self._knowledge_spaces.get(knowledge_space_id)

    def retrieve(self, knowledge_space_id: str, question: str) -> list[str] | None:
        """
        Retrieve the chunks of a knowledge space most relevant to a question.

        Args:
            knowledge_space_id: The session's knowledge space
            question: The user's question

        Returns:
            The relevant chunks, or None if RAG is disabled, the knowledge space is unknown, or nothing was found
        """
        if not self._enabled or knowledge_space_id not in self._knowledge_spaces:
            return None
        return self._database(knowledge_space_id).get_context(question)

    def store_chunks(self, knowledge_space_id: str, chunks: list[str]) -> None:
        """
        Add chunks to a knowledge space's collection.

        Works for a knowledge space created in another process too (DataWaeve): the collection name is derived from
        the ID.
        """
        self._database(knowledge_space_id).store(chunks)

    def close(self) -> None:
        """Close every open collection."""
        for database in self._databases.values():
            database.close()
        self._databases.clear()

    def _database(self, knowledge_space_id: str) -> QdrantDatabase:
        """The open collection of a knowledge space, opening it on first use."""
        if knowledge_space_id not in self._databases:
            knowledge_space = self._knowledge_spaces.get(knowledge_space_id) or KnowledgeSpace(
                knowledge_space_id=knowledge_space_id
            )
            self._databases[knowledge_space_id] = self._open_collection(knowledge_space.vector_collection_name)
            self._logger.info(f"Opened the collection of knowledge space: {knowledge_space_id}")
        return self._databases[knowledge_space_id]
