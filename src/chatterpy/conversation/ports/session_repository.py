# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Protocol

from chatterpy.conversation.domain.session import Session


class SessionRepositoryPort(Protocol):
    """
    Where sessions are kept, each with its conversation. A session is loaded, changed and saved as a whole, except when
    a person changes its settings.
    """

    def save(self, session: Session) -> None:
        """Add a new session, or store the changes to an existing one."""
        ...

    def save_settings(self, session: Session) -> None:
        """
        Store all the settings of an existing session, chosen by a person, even those equal to the defaults. Nothing
        else of the session is stored, and a session deleted in the meantime is not added again.
        """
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
