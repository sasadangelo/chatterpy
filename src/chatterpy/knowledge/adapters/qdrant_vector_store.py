# -----------------------------------------------------------------------------
# Copyright (c) 2025 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import os
from typing import ClassVar

from langchain_core.embeddings import Embeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams

from chatterpy.core import LoggerManager
from chatterpy.knowledge.domain.scored_chunk import ScoredChunk
from chatterpy.model_gateway.ports.embedding_model import EmbeddingModelPort

# The payload key of the source ID in each chunk
SOURCE_ID = "source_id"


class _PortEmbeddings(Embeddings):
    """LangChain's Embeddings interface on an EmbeddingModelPort, as LangChain's Qdrant store requires."""

    def __init__(self, model: EmbeddingModelPort) -> None:
        self._model: EmbeddingModelPort = model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._model.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._model.embed_query(text)


class QdrantVectorStoreAdapter:
    """
    VectorStorePort on a local Qdrant storage folder, through LangChain's Qdrant store.

    The Qdrant client is opened on first use, so a process that never uses RAG never locks the storage folder.
    """

    # Qdrant's local/embedded mode only allows a single QdrantClient to hold the lock on a storage path at a time -
    # even across two clients in the same process. Since each browser tab builds its own adapter (same storage path),
    # all adapters share one QdrantClient per path, ref-counted so it's only closed once nothing needs it anymore.
    _clients: ClassVar[dict[str, QdrantClient]] = {}
    _client_refs: ClassVar[dict[str, int]] = {}

    def __init__(
        self,
        path: str,
        vector_size: int,
        distance: str,
        embeddings: EmbeddingModelPort,
    ) -> None:
        """
        Args:
            path: The Qdrant storage folder (``~`` is expanded); created if missing
            vector_size: The size of the embedding vectors, used when a collection is created
            distance: The distance function of new collections: Cosine, Euclid or Dot
            embeddings: The embedding model that turns chunks and queries into vectors
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._path: str = os.path.expanduser(path)
        self._vector_size: int = vector_size
        self._distance: str = distance
        self._embeddings: Embeddings = _PortEmbeddings(embeddings)
        self._client: QdrantClient | None = None
        self._stores: dict[str, QdrantVectorStore] = {}

    def add_chunks(self, collection: str, chunks: list[str], source_id: str) -> None:
        """Embed and store chunks in a collection, creating it if needed; each payload has the source ID."""
        if chunks:
            self._store(collection).add_texts(texts=chunks, metadatas=[{SOURCE_ID: source_id}] * len(chunks))

    def search(self, collection: str, query: str, k: int) -> list[ScoredChunk]:
        """
        The k chunks of a collection closest to the query, creating it if needed.

        Qdrant's score is a similarity for Cosine and Dot, but a distance for Euclid, where lower is closer: it
        becomes 1 / (1 + distance), so that for every distance function a higher score means a closer chunk.
        """
        found = self._store(collection).similarity_search_with_score(query=query, k=k)
        return [ScoredChunk(text=document.page_content, score=self._similarity(score)) for document, score in found]

    def delete_collection(self, collection: str) -> None:
        """
        Delete a collection and its chunks, if it exists.

        A storage folder that does not exist yet has no collections, so it is not created just to delete one. If the
        client was opened only for this, it is released again, so the folder stays free for other processes
        (DataWaeve).
        """
        self._stores.pop(collection, None)
        opened_here: bool = self._client is None
        if opened_here and not os.path.isdir(self._path):
            return
        client = self._open_client()
        try:
            if client.collection_exists(collection_name=collection):
                client.delete_collection(collection_name=collection)
                self._logger.info(f"Qdrant collection {collection} deleted.")
        finally:
            if opened_here:
                self.close()

    def close(self) -> None:
        """Release this adapter's reference to the shared Qdrant client, closing it once unused."""
        if self._client is None:
            return
        self._client = None
        self._stores.clear()

        path = self._path
        QdrantVectorStoreAdapter._client_refs[path] = QdrantVectorStoreAdapter._client_refs.get(path, 1) - 1
        if QdrantVectorStoreAdapter._client_refs[path] > 0:
            return

        client = QdrantVectorStoreAdapter._clients.pop(path, None)
        QdrantVectorStoreAdapter._client_refs.pop(path, None)
        try:
            if client is not None:
                client.close()
        except Exception:
            self._logger.exception("Error during Qdrant client cleanup")

    def _store(self, collection: str) -> QdrantVectorStore:
        """LangChain's store on a collection, opening the client and creating the collection on first use."""
        if collection not in self._stores:
            client = self._open_client()
            self._ensure_collection_exists(client, collection)
            self._stores[collection] = QdrantVectorStore(
                client=client,
                collection_name=collection,
                embedding=self._embeddings,
                distance=Distance(self._distance),
            )
        return self._stores[collection]

    def _similarity(self, score: float) -> float:
        """Qdrant's score as a similarity: higher is closer."""
        return 1.0 / (1.0 + score) if Distance(self._distance) is Distance.EUCLID else score

    def _open_client(self) -> QdrantClient:
        """The shared client of the storage folder, creating the folder and the client as needed."""
        if self._client is not None:
            return self._client

        if not os.path.exists(path=self._path):
            os.makedirs(name=self._path)
            self._logger.info(f"Created the folder: {self._path}")
        elif not os.path.isdir(s=self._path):
            raise NotADirectoryError(f"{self._path} exists but is not a directory.")
        else:
            self._logger.info(f"Qdrant directory already exists: {self._path}")

        if self._path not in QdrantVectorStoreAdapter._clients:
            QdrantVectorStoreAdapter._clients[self._path] = QdrantClient(path=self._path)
            QdrantVectorStoreAdapter._client_refs[self._path] = 0
        QdrantVectorStoreAdapter._client_refs[self._path] += 1
        self._client = QdrantVectorStoreAdapter._clients[self._path]
        return self._client

    def _ensure_collection_exists(self, client: QdrantClient, collection: str) -> None:
        """Create the collection if it doesn't exist."""
        try:
            client.get_collection(collection_name=collection)
            self._logger.info(f"Qdrant collection {collection} already exists.")
        except ValueError:
            self._logger.info(f"Qdrant collection {collection} does not exist. Creating the collection...")
            client.create_collection(
                collection_name=collection,
                vectors_config=VectorParams(size=self._vector_size, distance=Distance(self._distance)),
            )
            self._logger.info(f"Collection {collection} created.")

    def __del__(self) -> None:
        """Release the client when the adapter is garbage-collected, also during interpreter shutdown."""
        try:
            self.close()
        except Exception:  # nosec B110 - at interpreter shutdown even logging can fail
            pass
