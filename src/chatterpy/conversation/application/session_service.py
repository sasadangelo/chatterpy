# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import uuid
from collections.abc import Callable

from langchain_core.messages.base import BaseMessage

from chatterpy.conversation.domain.session import Session
from chatterpy.conversation.ports.retrieval import RetrievalPort
from chatterpy.core import LoggerManager
from chatterpy.memory import BaseChatMemoryStrategy


class SessionService:
    """
    Manages the chat sessions of one interface (a CLI process or a browser tab) and the current one.

    Each session maintains its own conversation history and unique identifier, and owns one knowledge space in the
    Knowledge context, with the same ID. The current session will move to the interfaces in migration step 0.7.
    """

    def __init__(
        self,
        system_message: str,
        memory_strategy: Callable[[], BaseChatMemoryStrategy],
        retrieval: RetrievalPort,
    ) -> None:
        """
        Initialize the service with a first, current session.

        Args:
            system_message: The system prompt that defines the AI's behavior for all sessions
            memory_strategy: Returns the memory strategy for a new session's conversation
            retrieval: The Knowledge context, to create each session's knowledge space
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._system_message: str = system_message
        self._memory_strategy: Callable[[], BaseChatMemoryStrategy] = memory_strategy
        self._retrieval: RetrievalPort = retrieval
        self._sessions: dict[str, Session] = {}
        self._current_session_id: str | None = None

        # Create the first default session
        self._add_session()
        self._logger.info("SessionService initialized")

    def _add_session(self, session_id: str | None = None, session_name: str | None = None) -> Session:
        """
        Create a session and its knowledge space; the first session becomes the current one.

        A session owns exactly one knowledge space: the knowledge space ID is always the session ID, so the Qdrant
        collection for a session (`ks_{session_id}`) can be derived deterministically by any process, without shared
        runtime state.
        """
        session_id = session_id if session_id else str(uuid.uuid4())

        # The knowledge space shares the session's ID: 1 session = 1 knowledge space
        self._retrieval.create_knowledge_space(knowledge_space_id=session_id)

        session = Session(
            system_message=self._system_message,
            memory_strategy=self._memory_strategy(),
            session_id=session_id,
            session_name=session_name,
            knowledge_space_id=session_id,
        )
        self._sessions[session.session_id] = session

        # Set as current session if it's the first one or no current session exists
        if self._current_session_id is None:
            self._current_session_id = session.session_id

        self._logger.info(
            f"Session created: {session.session_id} ({session.session_name}) "
            f"with knowledge space: {session.knowledge_space_id}"
        )
        return session

    def create_session(self) -> str:
        """
        Create a new session and switch to it.

        Returns:
            The ID of the newly created session
        """
        session = self._add_session()
        self.switch_session(session.session_id)
        self._logger.info(f"Created and switched to new session: {session.session_id}")
        return session.session_id

    def get_session(self, session_id: str) -> Session | None:
        """The session with this ID, or None."""
        return self._sessions.get(session_id)

    def get_current_session(self) -> Session | None:
        """The current session, or None if there is none."""
        if self._current_session_id is None:
            return None
        return self._sessions.get(self._current_session_id)

    def get_session_id(self) -> str | None:
        """The ID of the current session, or None if there is none."""
        return self._current_session_id

    def switch_session(self, session_id: str) -> bool:
        """
        Switch to a different session.

        Args:
            session_id: The ID of the session to switch to

        Returns:
            True if the switch was successful, False if the session doesn't exist
        """
        if session_id in self._sessions:
            self._current_session_id = session_id
            self._logger.info(f"Switched to session: {session_id}")
            return True
        self._logger.warning(f"Session not found: {session_id}")
        return False

    def delete_session(self, session_id: str) -> bool:
        """
        Delete a session by its ID. The last session cannot be deleted.

        Args:
            session_id: The unique session identifier

        Returns:
            True if the session was deleted, False if it doesn't exist or is the last one
        """
        if session_id not in self._sessions:
            self._logger.warning(f"Cannot delete session: {session_id} not found")
            return False

        # Don't allow deleting the last session
        if len(self._sessions) == 1:
            self._logger.warning("Cannot delete the last session")
            return False

        # If deleting the current session, switch to another one
        if session_id == self._current_session_id:
            self._current_session_id = next(sid for sid in self._sessions if sid != session_id)

        del self._sessions[session_id]
        self._logger.info(f"Session deleted: {session_id}")
        return True

    def list_sessions(self) -> list[dict[str, str]]:
        """All sessions, as dictionaries with their ID and name."""
        return [{"id": session.session_id, "name": session.session_name} for session in self._sessions.values()]

    def get_session_count(self) -> int:
        """The number of sessions."""
        return len(self._sessions)

    def clear_conversation(self) -> None:
        """Clear the conversation history of the current session."""
        current_session = self.get_current_session()
        if current_session is not None:
            current_session.conversation.clear_history()

    def get_messages(self) -> list[BaseMessage]:
        """The messages of the current session's conversation."""
        current_session = self.get_current_session()
        return current_session.conversation.get_full_history() if current_session else []

    def get_message_count(self) -> int:
        """The number of messages in the current session's conversation."""
        current_session = self.get_current_session()
        return current_session.conversation.get_message_count() if current_session else 0
