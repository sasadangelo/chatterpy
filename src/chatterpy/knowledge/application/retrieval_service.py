# -----------------------------------------------------------------------------
# Copyright (c) 2025 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from chatterpy.core import LoggerManager
from chatterpy.knowledge.domain.knowledge_space import Embedding, KnowledgeSpace
from chatterpy.knowledge.domain.scored_chunk import ScoredChunk
from chatterpy.knowledge.ports.knowledge_space_repository import KnowledgeSpaceRepositoryPort
from chatterpy.knowledge.ports.vector_store import VectorStorePort


class RetrievalService:
    """
    Knowledge spaces and retrieval (RAG: Retrieval Augmented Generation).

    Creates and deletes the knowledge spaces of sessions and finds the chunks relevant to a question. Each knowledge
    space has its own collection in the vector store, so documents are isolated between sessions. Implements the
    Conversation context's `RetrievalPort`.
    """

    def __init__(
        self,
        enabled: bool,
        embedding: Embedding,
        knowledge_spaces: KnowledgeSpaceRepositoryPort,
        vector_store: VectorStorePort,
        top_k_chunks: int,
        min_relevance_score: float | None = None,
    ) -> None:
        """
        Args:
            enabled: Whether answers use retrieved context and documents can be added
            embedding: The configured embedding settings, recorded in each new knowledge space
            knowledge_spaces: Where knowledge spaces are kept
            vector_store: Where the chunks of every knowledge space are stored
            top_k_chunks: How many chunks a retrieval returns at most
            min_relevance_score: The lowest similarity score of a chunk worth using; None keeps every chunk
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._enabled: bool = enabled
        self._embedding: Embedding = embedding
        self._knowledge_spaces: KnowledgeSpaceRepositoryPort = knowledge_spaces
        self._vector_store: VectorStorePort = vector_store
        self._top_k_chunks: int = top_k_chunks
        self._min_relevance_score: float | None = min_relevance_score

    def is_enabled(self) -> bool:
        """Whether answers use retrieved context and documents can be added."""
        return self._enabled

    def create_knowledge_space(self, knowledge_space_id: str) -> None:
        """
        Create the knowledge space of a new session, with the configured embedding settings. Its collection is created
        in the vector store only when first used.

        Args:
            knowledge_space_id: The knowledge space ID, equal to the session ID
        """
        self._knowledge_spaces.add(KnowledgeSpace(knowledge_space_id=knowledge_space_id, embedding=self._embedding))
        self._logger.info(f"Knowledge space created: {knowledge_space_id}")

    def delete_knowledge_space(self, knowledge_space_id: str) -> None:
        """Delete the knowledge space of a deleted session, with its sources, its collection and its chunks."""
        knowledge_space: KnowledgeSpace | None = self._knowledge_spaces.get(knowledge_space_id)
        if knowledge_space is None:
            self._logger.warning(f"Knowledge space to delete not found: {knowledge_space_id}")
            return
        self._knowledge_spaces.delete(knowledge_space_id)
        self._vector_store.delete_collection(knowledge_space.vector_collection_name)
        self._logger.info(f"Knowledge space deleted: {knowledge_space_id}")

    def get_knowledge_space(self, knowledge_space_id: str) -> KnowledgeSpace | None:
        """The knowledge space with this ID, or None."""
        return self._knowledge_spaces.get(knowledge_space_id)

    def embedding_mismatch(self, knowledge_space: KnowledgeSpace) -> str | None:
        """
        Why the configured embedding settings cannot be used with a knowledge space, or None if they can.

        Chunks embedded with one model cannot be compared with a question embedded with another.
        """
        stored, configured = knowledge_space.embedding, self._embedding
        if (stored.model, stored.vector_size) == (configured.model, configured.vector_size):
            return None
        return (
            f"The documents of this session were embedded with {stored.model} ({stored.vector_size} dimensions), "
            f"but {configured.model} ({configured.vector_size} dimensions) is configured."
        )

    def retrieve(self, knowledge_space_id: str, question: str) -> list[str] | None:
        """
        Retrieve the chunks of a knowledge space most relevant to a question, leaving out those below the minimum
        relevance score.

        Args:
            knowledge_space_id: The session's knowledge space
            question: The user's question

        Returns:
            The relevant chunks, or None if RAG is disabled, the knowledge space is unknown or was embedded with
            another model, or nothing relevant enough was found
        """
        if not self._enabled:
            return None
        knowledge_space: KnowledgeSpace | None = self._knowledge_spaces.get(knowledge_space_id)
        if knowledge_space is None:
            return None
        if mismatch := self.embedding_mismatch(knowledge_space):
            self._logger.warning(f"No retrieval for {knowledge_space_id}: {mismatch}")
            return None
        found: list[ScoredChunk] = self._vector_store.search(
            knowledge_space.vector_collection_name, question, self._top_k_chunks
        )
        relevant: list[str] = [chunk.text for chunk in found if self._is_relevant(chunk)]
        self._log_retrieval(knowledge_space_id, found, kept=len(relevant))
        return relevant or None

    def store_chunks(self, knowledge_space: KnowledgeSpace, chunks: list[str], source_id: str) -> None:
        """Add the chunks of a source to a knowledge space's collection."""
        self._vector_store.add_chunks(knowledge_space.vector_collection_name, chunks, source_id)

    def close(self) -> None:
        """Release the vector store."""
        self._vector_store.close()

    def _is_relevant(self, chunk: ScoredChunk) -> bool:
        """Whether a chunk is close enough to the question to be used."""
        return self._min_relevance_score is None or chunk.score >= self._min_relevance_score

    def _log_retrieval(self, knowledge_space_id: str, found: list[ScoredChunk], kept: int) -> None:
        """Log how many of the chunks found were kept, with what is needed to tune the minimum score."""
        best: str = f"{max(chunk.score for chunk in found):.3f}" if found else "none"
        self._logger.info(
            f"Retrieval for {knowledge_space_id}: kept {kept} of {len(found)} chunks "
            f"(best score: {best}, minimum: {self._min_relevance_score})"
        )
