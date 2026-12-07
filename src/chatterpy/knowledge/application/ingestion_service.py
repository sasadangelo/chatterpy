# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Mapping

from chatterpy.core import LoggerManager
from chatterpy.knowledge.application.retrieval_service import RetrievalService
from chatterpy.knowledge.domain.source import Source, SourceKind, is_valid_wikipedia_url
from chatterpy.knowledge.ports.source_loader import SourceLoaderPort
from chatterpy.knowledge.ports.text_splitter import TextSplitterPort


class IngestionService:
    """
    Document ingestion: loads a source, splits it into chunks and stores them in a knowledge space.

    Used by the chat interfaces (uploads into the current session) and by DataWaeve (ingestion into a session given
    by ID, from another process).
    """

    def __init__(
        self,
        loaders: Mapping[SourceKind, SourceLoaderPort],
        text_splitter: TextSplitterPort,
        knowledge_spaces: RetrievalService,
    ) -> None:
        """
        Args:
            loaders: The loader of each kind of source
            text_splitter: Splits a document's text into chunks
            knowledge_spaces: Where chunks are stored
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._loaders: Mapping[SourceKind, SourceLoaderPort] = loaders
        self._text_splitter: TextSplitterPort = text_splitter
        self._knowledge_spaces: RetrievalService = knowledge_spaces

    def chunk_source(self, source: Source) -> list[str]:
        """
        Load a source and split its text into chunks.

        Args:
            source: The data source to load (PDF, Wikipedia page, ...)

        Returns:
            The list of text chunks extracted from the source; empty when nothing could be read
        """
        text: str = self._loaders[source.kind].load(source)
        return self._text_splitter.split(text) if text else []

    def ingest_sources(self, knowledge_space_id: str, sources: list[Source]) -> int:
        """
        Chunk and store a list of sources into a knowledge space (used by DataWaeve).

        Args:
            knowledge_space_id: The target session's knowledge space
            sources: The data sources to ingest

        Returns:
            The total number of chunks stored
        """
        total_chunks = 0
        for source in sources:
            chunks: list[str] = self.chunk_source(source)
            self._knowledge_spaces.store_chunks(knowledge_space_id, chunks)
            total_chunks += len(chunks)
            self._logger.info(f"Ingested {len(chunks)} chunks into knowledge space: {knowledge_space_id}")
        return total_chunks

    def ingest_pdf(self, knowledge_space_id: str, filename: str, content: bytes) -> tuple[bool, str]:
        """
        Ingest an uploaded PDF file into a session's knowledge space.

        Documents are additive: multiple PDFs can be ingested into the same session over time, they all accumulate
        in that session's collection.

        Args:
            knowledge_space_id: The session's knowledge space
            filename: The original PDF file name (used in messages)
            content: The raw bytes of the uploaded PDF

        Returns:
            A tuple (success, message) describing the outcome
        """
        if not self._can_ingest(knowledge_space_id):
            return False, "RAG is not enabled for this session."

        chunks: list[str] = self.chunk_source(Source(kind=SourceKind.PDF, location=filename, content=content))
        if not chunks:
            return False, f"No content could be extracted from '{filename}'."

        self._knowledge_spaces.store_chunks(knowledge_space_id, chunks)
        self._logger.info(f"Ingested {len(chunks)} chunks from '{filename}' into knowledge space")
        return True, f"Ingested {len(chunks)} chunks from '{filename}' into this session."

    def ingest_wikipedia(self, knowledge_space_id: str, url: str) -> tuple[bool, str]:
        """
        Ingest a Wikipedia page into a session's knowledge space.

        Documents are additive: multiple Wikipedia pages can be ingested into the same session over time, they all
        accumulate in that session's collection.

        Args:
            knowledge_space_id: The session's knowledge space
            url: The URL of the Wikipedia page to ingest

        Returns:
            A tuple (success, message) describing the outcome
        """
        if not is_valid_wikipedia_url(url=url):
            return False, f"Invalid Wikipedia URL: {url}"

        if not self._can_ingest(knowledge_space_id):
            return False, "RAG is not enabled for this session."

        chunks: list[str] = self.chunk_source(Source(kind=SourceKind.WIKIPEDIA, location=url))
        if not chunks:
            return False, f"No content could be extracted from: {url}"

        self._knowledge_spaces.store_chunks(knowledge_space_id, chunks)
        self._logger.info(f"Ingested {len(chunks)} chunks from '{url}' into knowledge space")
        return True, f"Ingested {len(chunks)} chunks from Wikipedia into this session."

    def _can_ingest(self, knowledge_space_id: str) -> bool:
        """Uploads from the chat need RAG enabled and a knowledge space created by this process."""
        return (
            self._knowledge_spaces.is_enabled()
            and self._knowledge_spaces.get_knowledge_space(knowledge_space_id) is not None
        )
