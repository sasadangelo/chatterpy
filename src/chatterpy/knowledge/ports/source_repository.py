# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Port: where the sources of each knowledge space are kept."""

from typing import Protocol

from chatterpy.knowledge.domain.source import Source


class DuplicateSourceError(ValueError):
    """The knowledge space already holds a document with the same content, ingested or being ingested."""

    def __init__(self, source: Source) -> None:
        super().__init__(f"Already in knowledge space {source.knowledge_space_id}: {source.name}")
        self.source: Source = source


class UnknownKnowledgeSpaceError(LookupError):
    """No knowledge space has the given ID."""

    def __init__(self, knowledge_space_id: str) -> None:
        super().__init__(f"Knowledge space not found: {knowledge_space_id}")
        self.knowledge_space_id: str = knowledge_space_id


class SourceRepositoryPort(Protocol):
    """Where the sources of each knowledge space are kept, with their ingestion status."""

    def add(self, source: Source) -> None:
        """
        Add a new source.

        Raises:
            DuplicateSourceError: If its knowledge space holds a source with the same content hash that did not fail
            UnknownKnowledgeSpaceError: If its knowledge space does not exist
        """
        ...

    def save(self, source: Source) -> None:
        """Store the status, chunk count and error of a source that was added."""
        ...

    def list(self, knowledge_space_id: str) -> list[Source]:
        """The sources of a knowledge space, oldest first."""
        ...
