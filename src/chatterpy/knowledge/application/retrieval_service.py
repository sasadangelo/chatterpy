# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from chatterpy.core import LoggerManager
from chatterpy.knowledge.domain.knowledge_space import KnowledgeSpace
from chatterpy.knowledge.ports.vector_store import VectorStorePort


class RetrievalService:
    """
    Knowledge spaces and retrieval (RAG: Retrieval Augmented Generation).

    Keeps the knowledge spaces created for sessions and finds the chunks relevant to a question. Each knowledge space
    has its own collection in the vector store, so documents are isolated between sessions. Implements the
    Conversation context's `RetrievalPort`.
    """

    def __init__(
        self,
        enabled: bool,
        embedding_provider: str,
        embedding_model: str,
        vector_store: VectorStorePort,
        top_k_chunks: int,
    ) -> None:
        """
        Args:
            enabled: Whether answers use retrieved context and documents can be added from the chat
            embedding_provider: Recorded in each new knowledge space
            embedding_model: Recorded in each new knowledge space
            vector_store: Where the chunks of every knowledge space are stored
            top_k_chunks: How many chunks a retrieval returns at most
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._enabled: bool = enabled
        self._embedding_provider: str = embedding_provider
        self._embedding_model: str = embedding_model
        self._vector_store: VectorStorePort = vector_store
        self._top_k_chunks: int = top_k_chunks
        self._knowledge_spaces: dict[str, KnowledgeSpace] = {}

    def is_enabled(self) -> bool:
        """Whether answers use retrieved context and documents can be added from the chat."""
        return self._enabled

    def create_knowledge_space(self, knowledge_space_id: str) -> None:
        """
        Create the knowledge space of a new session. Its collection is created only when first used.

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

    def delete_knowledge_space(self, knowledge_space_id: str) -> None:
        """
        Delete the knowledge space of a deleted session, with its collection and its chunks.

        Works for a knowledge space created in another process too: the collection name is derived from the ID.
        """
        collection: str = self._collection(knowledge_space_id)
        self._knowledge_spaces.pop(knowledge_space_id, None)
        self._vector_store.delete_collection(collection)
        self._logger.info(f"Knowledge space deleted: {knowledge_space_id}")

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
        return self._vector_store.search(self._collection(knowledge_space_id), question, self._top_k_chunks)

    def store_chunks(self, knowledge_space_id: str, chunks: list[str]) -> None:
        """
        Add chunks to a knowledge space's collection.

        Works for a knowledge space created in another process too (DataWaeve): the collection name is derived from
        the ID.
        """
        self._vector_store.add_chunks(self._collection(knowledge_space_id), chunks)

    def close(self) -> None:
        """Release the vector store."""
        self._vector_store.close()

    def _collection(self, knowledge_space_id: str) -> str:
        """The vector store collection of a knowledge space."""
        knowledge_space = self._knowledge_spaces.get(knowledge_space_id) or KnowledgeSpace(
            knowledge_space_id=knowledge_space_id
        )
        return knowledge_space.vector_collection_name
