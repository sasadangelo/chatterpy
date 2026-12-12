# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Port: where knowledge spaces are kept."""

from typing import Protocol

from chatterpy.knowledge.domain.knowledge_space import KnowledgeSpace


class KnowledgeSpaceRepositoryPort(Protocol):
    """Where knowledge spaces are kept. Deleting one deletes its sources too."""

    def add(self, knowledge_space: KnowledgeSpace) -> None:
        """Add a new knowledge space."""
        ...

    def get(self, knowledge_space_id: str) -> KnowledgeSpace | None:
        """The knowledge space with this ID, or None."""
        ...

    def delete(self, knowledge_space_id: str) -> bool:
        """Delete a knowledge space and its sources; False if there is none with this ID."""
        ...
