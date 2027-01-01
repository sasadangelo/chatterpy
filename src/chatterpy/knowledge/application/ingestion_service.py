# -----------------------------------------------------------------------------
# Copyright (c) 2025 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Knowledge use cases: ingesting documents and listing them."""

import os
from collections.abc import Mapping

from chatterpy.core import LoggerManager
from chatterpy.knowledge.application.retrieval_service import RetrievalService
from chatterpy.knowledge.domain.knowledge_space import KnowledgeSpace
from chatterpy.knowledge.domain.source import (
    Source,
    SourceKind,
    content_hash,
    is_valid_wikipedia_url,
    wikipedia_title,
)
from chatterpy.knowledge.ports.source_loader import SourceLoaderPort
from chatterpy.knowledge.ports.source_repository import DuplicateSourceError, SourceRepositoryPort
from chatterpy.knowledge.ports.text_splitter import TextSplitterPort


class IngestionService:
    """
    Document ingestion: loads a document, splits it into chunks and stores them in a knowledge space.

    Every document is recorded as a Source, pending while it is ingested, then ready or failed. A knowledge space holds
    a document once. Used by the chat interfaces (uploads into the selected session) and by DataWaeve (ingestion into
    a session given by ID, from another process).
    """

    def __init__(
        self,
        loaders: Mapping[SourceKind, SourceLoaderPort],
        text_splitter: TextSplitterPort,
        knowledge_spaces: RetrievalService,
        sources: SourceRepositoryPort,
    ) -> None:
        """
        Args:
            loaders: The loader of each kind of source
            text_splitter: Splits a document's text into chunks
            knowledge_spaces: The knowledge spaces, and where their chunks are stored
            sources: Where the sources are recorded
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._loaders: Mapping[SourceKind, SourceLoaderPort] = loaders
        self._text_splitter: TextSplitterPort = text_splitter
        self._knowledge_spaces: RetrievalService = knowledge_spaces
        self._sources: SourceRepositoryPort = sources

    def ingest_pdf(
        self, knowledge_space_id: str, filename: str, content: bytes, location: str | None = None
    ) -> tuple[bool, str]:
        """
        Ingest a PDF file into a session's knowledge space.

        Args:
            knowledge_space_id: The session's knowledge space
            filename: The file name, shown in messages and in the list of sources
            content: The bytes of the file
            location: Where the file was read from; the file name for an upload

        Returns:
            A tuple (success, message) describing the outcome
        """
        name: str = os.path.basename(filename)
        return self._ingest(knowledge_space_id, SourceKind.PDF, name, location or filename, content)

    def ingest_wikipedia(self, knowledge_space_id: str, url: str) -> tuple[bool, str]:
        """
        Ingest a Wikipedia page into a session's knowledge space.

        Returns:
            A tuple (success, message) describing the outcome
        """
        if not is_valid_wikipedia_url(url=url):
            return False, f"Invalid Wikipedia URL: {url}"
        return self._ingest(knowledge_space_id, SourceKind.WIKIPEDIA, wikipedia_title(url), url, None)

    def list_sources(self, knowledge_space_id: str) -> list[Source]:
        """The documents of a knowledge space, oldest first, with their status."""
        return self._sources.list(knowledge_space_id)

    def _ingest(
        self, knowledge_space_id: str, kind: SourceKind, name: str, location: str, content: bytes | None
    ) -> tuple[bool, str]:
        """Record the source, store its chunks, then mark it ready, or failed with the reason."""
        if not self._knowledge_spaces.is_enabled():
            return False, "RAG is not enabled."
        knowledge_space: KnowledgeSpace | None = self._knowledge_spaces.get_knowledge_space(knowledge_space_id)
        if knowledge_space is None:
            return False, f"No session with ID {knowledge_space_id}."
        if mismatch := self._knowledge_spaces.embedding_mismatch(knowledge_space):
            return False, f"'{name}' was not added. {mismatch}"

        source = Source(
            knowledge_space_id=knowledge_space_id,
            kind=kind,
            name=name,
            location=location,
            content_hash=content_hash(kind, location, content),
        )
        try:
            self._sources.add(source)
        except DuplicateSourceError:
            return False, f"'{name}' is already in this session."

        try:
            text: str = self._loaders[kind].load(location, content)
            chunks: list[str] = self._text_splitter.split(text) if text else []
            if chunks:
                self._knowledge_spaces.store_chunks(knowledge_space, chunks, source.id)
        except Exception as e:
            reason: str = str(e) or e.__class__.__name__
            self._logger.exception(f"Ingestion of '{location}' failed")
            source.mark_failed(reason)
            self._sources.save(source)
            return False, f"'{name}' could not be added: {reason}"

        if not chunks:
            source.mark_failed("No content could be extracted")
            self._sources.save(source)
            return False, f"No content could be extracted from '{name}'."

        source.mark_ready(chunk_count=len(chunks))
        self._sources.save(source)
        self._logger.info(f"Ingested {len(chunks)} chunks from '{location}' into knowledge space {knowledge_space_id}")
        return True, f"Ingested {len(chunks)} chunks from '{name}' into this session."
