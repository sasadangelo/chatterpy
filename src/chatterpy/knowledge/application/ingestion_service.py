# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import os
import tempfile

from langchain_text_splitters import TokenTextSplitter

from chatterpy.core import LoggerManager
from chatterpy.datasources.data_source import Source
from chatterpy.datasources.pdf_source import PDFSource
from chatterpy.datasources.wikipedia_source import WikipediaSource, is_valid_wikipedia_url
from chatterpy.knowledge.application.retrieval_service import RetrievalService


class IngestionService:
    """
    Document ingestion: loads a source, splits it into chunks and stores them in a knowledge space.

    Used by the chat interfaces (uploads into the current session) and by DataWaeve (ingestion into a session given
    by ID, from another process).
    """

    def __init__(self, chunk_size: int, chunk_overlap: int, knowledge_spaces: RetrievalService) -> None:
        """
        Args:
            chunk_size: Maximum number of tokens in a chunk
            chunk_overlap: Number of tokens shared by consecutive chunks
            knowledge_spaces: Where chunks are stored
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._chunk_size: int = chunk_size
        self._chunk_overlap: int = chunk_overlap
        self._knowledge_spaces: RetrievalService = knowledge_spaces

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
        text_splitter = TokenTextSplitter(chunk_size=self._chunk_size, chunk_overlap=self._chunk_overlap)
        return text_splitter.split_text(text)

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
            filename: The original PDF file name (used for the temp file and messages)
            content: The raw bytes of the uploaded PDF

        Returns:
            A tuple (success, message) describing the outcome
        """
        if not self._can_ingest(knowledge_space_id):
            return False, "RAG is not enabled for this session."

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = os.path.join(tmp_dir, filename)
            with open(tmp_path, "wb") as f:
                f.write(content)
            chunks: list[str] = self.chunk_source(PDFSource(path=tmp_path))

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

        chunks: list[str] = self.chunk_source(WikipediaSource(source=url))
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
