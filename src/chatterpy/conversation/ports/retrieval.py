# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Protocol


class RetrievalPort(Protocol):
    """
    What the Conversation context needs from the Knowledge context.

    Conversation knows a session's knowledge space only by its ID; it never imports the Knowledge context.
    Implemented by `chatterpy.knowledge.application.retrieval_service.RetrievalService`.
    """

    def is_enabled(self) -> bool:
        """Whether answers use retrieved context at all."""
        ...

    def create_knowledge_space(self, knowledge_space_id: str) -> None:
        """Create the knowledge space of a new session."""
        ...

    def delete_knowledge_space(self, knowledge_space_id: str) -> None:
        """Delete the knowledge space of a deleted session, with its documents."""
        ...

    def retrieve(self, knowledge_space_id: str, question: str) -> list[str] | None:
        """The chunks of a knowledge space closest to a question, or None when there is nothing to use."""
        ...
