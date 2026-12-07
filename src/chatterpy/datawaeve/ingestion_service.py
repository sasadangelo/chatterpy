# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from langchain_text_splitters import TokenTextSplitter

from chatterpy.core import LoggerManager, chatterpy_config
from chatterpy.databases.qdrant_db import QdrantDatabase
from chatterpy.datasources.data_source import Source
from chatterpy.embeddings import EmbeddingProtocol, EmbeddingProtocolFactory


class IngestionService:
    """
    Shared document ingestion logic: loads a source, splits it into chunks and
    stores the chunks into a Qdrant collection.

    Used both by the standalone DataWeave CLI (which opens its own QdrantDatabase)
    and by ChatBOT (which reuses the current session's already-open RAG database).
    """

    def __init__(self) -> None:
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)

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
        chunk_size: int = chatterpy_config.rag.document_chunk_size
        chunk_overlap: int = chatterpy_config.rag.document_chunk_overlap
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
        target_collection: str = collection_name if collection_name else chatterpy_config.rag.qdrant_collection
        embedding_protocol: EmbeddingProtocol = EmbeddingProtocolFactory.get_embedding_protocol()
        db = QdrantDatabase(embeddings=embedding_protocol.embeddings, collection_name=collection_name)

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
