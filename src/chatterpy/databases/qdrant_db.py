# -----------------------------------------------------------------------------
# Copyright (c) 2025 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import os
from collections.abc import Iterable
from typing import ClassVar

from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams

from chatterpy.core import DistanceFunction, LoggerManager, RagConfig
from chatterpy.databases.db import Database

DEFAULT_QDRANT_PATH = "~/.qdrant"
DEFAULT_QDRANT_COLLECTION = "mycollection"
DEFAULT_RAG_TOP_K_CHUNKS = 10


class QdrantDatabase(Database):
    # Qdrant's local/embedded mode only allows a single QdrantClient to hold the lock
    # on a storage path at a time - even across two clients in the same process. Since
    # each session/knowledge space gets its own QdrantDatabase (different collection,
    # same storage path), all instances share one QdrantClient per path, ref-counted so
    # it's only closed once nothing needs it anymore.
    _clients: ClassVar[dict[str, QdrantClient]] = {}
    _client_refs: ClassVar[dict[str, int]] = {}

    def __init__(self, embeddings, config: RagConfig, collection_name: str | None = None) -> None:
        """
        Initialize QdrantDatabase with support for multiple collections.

        Args:
            embeddings: The embedding model to use
            config: The RAG settings (storage path, vector size, distance, top k)
            collection_name: Optional collection name. If not provided, uses the default from the settings
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._config: RagConfig = config
        self._qdrant_path = os.path.expanduser(config.qdrant_path)
        self._qdrant_collection = collection_name if collection_name else config.qdrant_collection
        self._closed = False

        # Verify if the path exists
        if not os.path.exists(path=self._qdrant_path):
            # If the path doesn't exist, create it
            os.makedirs(name=self._qdrant_path)
            self._logger.info(f"Created the folder: {self._qdrant_path}")
        elif not os.path.isdir(s=self._qdrant_path):
            # If the path exist but t's not a directory raise an error
            raise NotADirectoryError(f"{self._qdrant_path} exists but is not a directory.")
        else:
            # If the path exists and it is a directory
            self._logger.info(f"Qdrant directory already exists: {self._qdrant_path}")

        self._qdrant_client: QdrantClient = self._acquire_client(self._qdrant_path)
        self._embeddings = embeddings

        # Check if the collection already exists in the QDrant path
        self._ensure_collection_exists()

        self._qdrant_vectore_store = QdrantVectorStore(
            client=self._qdrant_client, collection_name=self._qdrant_collection, embedding=embeddings
        )

    @classmethod
    def _acquire_client(cls, path: str) -> QdrantClient:
        """Get the shared QdrantClient for a storage path, creating and ref-counting it as needed."""
        if path not in cls._clients:
            cls._clients[path] = QdrantClient(path=path)
            cls._client_refs[path] = 0
        cls._client_refs[path] += 1
        return cls._clients[path]

    def _ensure_collection_exists(self) -> None:
        """Ensure the collection exists, create it if it doesn't."""
        try:
            self._qdrant_client.get_collection(collection_name=self._qdrant_collection)
            self._logger.info(f"Qdrant collection {self._qdrant_collection} already exists.")
        except ValueError:
            self._logger.info(f"Qdrant collection {self._qdrant_collection} does not exist. Creating the collection...")
            embedding_vector_size: int = self._config.embedding_vector_size
            embedding_distance_function: DistanceFunction = self._config.embedding_distance_function
            self._qdrant_client.create_collection(
                collection_name=self._qdrant_collection,
                vectors_config=VectorParams(size=embedding_vector_size, distance=Distance(embedding_distance_function)),
            )
            self._logger.info(f"Collection {self._qdrant_collection} created.")

    def store(self, chunks: Iterable[str]) -> None:
        if chunks:
            self._qdrant_vectore_store.add_texts(texts=chunks)

    def get_context(self, user_message: str) -> list[str] | None:
        """
        Retrieve relevant context chunks for a user message.

        Args:
            user_message: The user's question/message

        Returns:
            List of relevant text chunks or None if no results
        """
        context: list[str] | None = None
        rag_top_k_chunks: int = self._config.top_k_chunks
        if self._qdrant_vectore_store:
            context = [
                c.page_content
                for c in self._qdrant_vectore_store.similarity_search(query=user_message, k=rag_top_k_chunks)
            ]
        return context

    def close(self) -> None:
        """Release this instance's reference to the shared Qdrant client, closing it once unused."""
        if self._closed:
            return
        self._closed = True

        path = self._qdrant_path
        QdrantDatabase._client_refs[path] = QdrantDatabase._client_refs.get(path, 1) - 1
        if QdrantDatabase._client_refs[path] > 0:
            return

        try:
            self._qdrant_client.close()
        except Exception:
            self._logger.exception("Error during Qdrant client cleanup")
        finally:
            QdrantDatabase._clients.pop(path, None)
            QdrantDatabase._client_refs.pop(path, None)

    def __del__(self) -> None:
        """
        Cleanup when object is destroyed.

        Note: This may be called during Python shutdown when some modules
        are already deallocated. The close() method handles this gracefully.
        """
        try:
            self.close()
        except Exception:
            self._logger.exception("Error during Qdrant client cleanup")
            pass
