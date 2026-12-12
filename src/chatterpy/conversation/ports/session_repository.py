# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Protocol

from chatterpy.conversation.domain.session import Session


class SessionRepositoryPort(Protocol):
    """Where sessions are kept, each with its conversation. A session is loaded, changed and saved as a whole."""

    def save(self, session: Session) -> None:
        """Add a new session, or store the changes to an existing one."""
        ...

    def get(self, session_id: str) -> Session | None:
        """The session with this ID, or None."""
        ...

    def list(self) -> list[Session]:
        """All sessions, oldest first."""
        ...

    def delete(self, session_id: str) -> bool:
        """Delete a session; False if there is none with this ID."""
        ...
