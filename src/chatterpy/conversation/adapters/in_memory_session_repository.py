# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from chatterpy.conversation.domain.session import Session


class InMemorySessionRepositoryAdapter:
    """SessionRepositoryPort in process memory: sessions are lost when the process ends (SQLite in roadmap step 1)."""

    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}

    def save(self, session: Session) -> None:
        self._sessions[session.id] = session

    def save_settings(self, session: Session) -> None:
        if session.id in self._sessions:
            self._sessions[session.id] = session

    def get(self, session_id: str) -> Session | None:
        return self._sessions.get(session_id)

    def list(self) -> list[Session]:
        return sorted(self._sessions.values(), key=lambda session: session.created_at)

    def delete(self, session_id: str) -> bool:
        return self._sessions.pop(session_id, None) is not None
