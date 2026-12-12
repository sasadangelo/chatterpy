# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.conversation.domain.message import Message
from chatterpy.conversation.domain.session import Session
from chatterpy.conversation.ports.retrieval import RetrievalPort
from chatterpy.conversation.ports.session_repository import SessionRepositoryPort
from chatterpy.core import LoggerManager


class SessionNotFoundError(LookupError):
    """No session has the given ID."""

    def __init__(self, session_id: str) -> None:
        super().__init__(f"Session not found: {session_id}")
        self.session_id: str = session_id


class SessionService:
    """
    Creates, lists, renames, clears and deletes sessions.

    Every operation names its session: which session a person is looking at is kept by the interface (the CLI, a
    browser tab), not here. Each session owns one knowledge space in the Knowledge context, with the same ID.
    """

    def __init__(
        self,
        system_message: str,
        memory_policy: MemoryPolicy,
        sessions: SessionRepositoryPort,
        retrieval: RetrievalPort,
    ) -> None:
        """
        Args:
            system_message: The system prompt that defines the AI's behavior for all sessions
            memory_policy: Which part of each session's history the model receives
            sessions: Where the sessions are kept
            retrieval: The Knowledge context, to create and delete each session's knowledge space
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._system_message: str = system_message
        self._memory_policy: MemoryPolicy = memory_policy
        self._sessions: SessionRepositoryPort = sessions
        self._retrieval: RetrievalPort = retrieval

    def create_session(self) -> Session:
        """Create a session with the default name, and its knowledge space with the same ID."""
        session = Session(system_message=self._system_message, memory_policy=self._memory_policy)
        self._retrieval.create_knowledge_space(knowledge_space_id=session.knowledge_space_id)
        self._sessions.save(session)
        self._logger.info(f"Session created: {session.id} with knowledge space {session.knowledge_space_id}")
        return session

    def get_session(self, session_id: str) -> Session:
        """
        The session with this ID.

        Raises:
            SessionNotFoundError: If there is none
        """
        session: Session | None = self._sessions.get(session_id)
        if session is None:
            raise SessionNotFoundError(session_id)
        return session

    def list_sessions(self) -> list[Session]:
        """All sessions, oldest first."""
        return self._sessions.list()

    def rename_session(self, session_id: str, name: str) -> Session:
        """
        Rename a session.

        Raises:
            SessionNotFoundError: If there is no session with this ID
            ValueError: If the name is empty
        """
        session: Session = self.get_session(session_id)
        session.rename(name)
        self._sessions.save(session)
        self._logger.info(f"Session {session.id} renamed to: {session.name}")
        return session

    def delete_session(self, session_id: str) -> None:
        """
        Delete a session and its knowledge space, with the knowledge space's documents.

        Raises:
            SessionNotFoundError: If there is no session with this ID
        """
        session: Session = self.get_session(session_id)
        self._sessions.delete(session.id)
        self._retrieval.delete_knowledge_space(knowledge_space_id=session.knowledge_space_id)
        self._logger.info(f"Session deleted: {session.id}, with its knowledge space")

    def clear_conversation(self, session_id: str) -> None:
        """
        Empty a session's history; its name and documents stay.

        Raises:
            SessionNotFoundError: If there is no session with this ID
        """
        session: Session = self.get_session(session_id)
        session.conversation.clear_history()
        self._sessions.save(session)
        self._logger.info(f"Conversation cleared: {session.id}")

    def get_messages(self, session_id: str) -> list[Message]:
        """
        A session's history, oldest first.

        Raises:
            SessionNotFoundError: If there is no session with this ID
        """
        return self.get_session(session_id).conversation.get_full_history()
