# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Callable

from langchain_core.embeddings import Embeddings
from langchain_text_splitters import TokenTextSplitter

from chatterpy.core import LoggerManager, RagConfig
from chatterpy.databases.qdrant_db import QdrantDatabase
from chatterpy.datasources.data_source import Source


class IngestionService:
    """
    Shared document ingestion logic: loads a source, splits it into chunks and
    stores the chunks into a Qdrant collection.

    Used both by the standalone DataWeave CLI (which opens its own QdrantDatabase)
    and by ChatBOT (which reuses the current session's already-open RAG database).
    """

    def __init__(self, config: RagConfig, embeddings: Callable[[], Embeddings]) -> None:
        """
        Args:
            config: The RAG settings (chunk size and overlap, Qdrant storage)
            embeddings: Returns the embedding model; called only when chunks are stored
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._config: RagConfig = config
        self._embeddings: Callable[[], Embeddings] = embeddings

    def chunk_source(self, source: Source) -> list[str]:
        """
        Load a source and split its text into chunks.

        Args:
            source: The data source to load (PDF, Wikipedia page, ...)

        Returns:
            The list of text chunks extracted from the source
        """
        source.load_data()
        text: str = source.get_text()
        chunk_size: int = self._config.document_chunk_size
        chunk_overlap: int = self._config.document_chunk_overlap
        text_splitter: TokenTextSplitter = TokenTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        return text_splitter.split_text(text)

    def ingest(self, sources: list[Source], collection_name: str | None = None) -> int:
        """
        Chunk and store a list of sources into a Qdrant collection.

        Opens its own QdrantDatabase/QdrantClient, so it must not be used
        concurrently with another client on the same local Qdrant path.

        Args:
            sources: The data sources to ingest
            collection_name: Optional target collection. If not provided, uses the
                            default collection from config

        Returns:
            The total number of chunks stored
        """
        target_collection: str = collection_name if collection_name else self._config.qdrant_collection
        db = QdrantDatabase(embeddings=self._embeddings(), config=self._config, collection_name=collection_name)

        total_chunks = 0
        try:
            for source in sources:
                chunks: list[str] = self.chunk_source(source)
                db.store(chunks)
                total_chunks += len(chunks)
                self._logger.info(f"Ingested {len(chunks)} chunks into collection: {target_collection}")
        finally:
            db.close()

        return total_chunks
