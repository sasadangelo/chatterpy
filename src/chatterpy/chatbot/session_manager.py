# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import uuid
from collections.abc import Callable

from chatterpy.chatbot.session import Session
from chatterpy.core import LoggerManager
from chatterpy.memory import BaseChatMemoryStrategy
from chatterpy.rag.knowledge_space import KnowledgeSpace


class SessionManager:
    """
    Manages multiple chat sessions and their associated knowledge spaces.

    This class provides functionality to create, retrieve, delete, and switch
    between multiple chat sessions. Each session maintains its own conversation
    history, unique identifier, and can be associated with a knowledge space
    for RAG functionality.
    """

    def __init__(
        self,
        system_message: str,
        memory_strategy: Callable[[], BaseChatMemoryStrategy],
        embedding_provider: str,
        embedding_model: str,
    ) -> None:
        """
        Initialize the SessionManager.

        Args:
            system_message: The system prompt that defines the AI's behavior
                          for all sessions
            memory_strategy: Returns the memory strategy for a new session's conversation
            embedding_provider: Recorded in each new knowledge space
            embedding_model: Recorded in each new knowledge space
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._system_message: str = system_message
        self._memory_strategy: Callable[[], BaseChatMemoryStrategy] = memory_strategy
        self._embedding_provider: str = embedding_provider
        self._embedding_model: str = embedding_model
        self._sessions: dict[str, Session] = {}
        self._knowledge_spaces: dict[str, KnowledgeSpace] = {}
        self._current_session_id: str | None = None

        # Create the first default session
        self.create_session()
        self._logger.info("SessionManager initialized")

    def create_session(
        self,
        session_id: str | None = None,
        session_name: str | None = None,
    ) -> Session:
        """
        Create a new session with an associated knowledge space.

        A session owns exactly one knowledge space: the knowledge space ID is always
        the session ID, so the Qdrant collection for a session (`ks_{session_id}`) can
        be derived deterministically by any process, without shared runtime state.

        Args:
            session_id: Optional session ID. If not provided, a new UUID will be generated
            session_name: Optional session name

        Returns:
            The newly created Session object
        """
        session_id = session_id if session_id else str(uuid.uuid4())

        # The knowledge space shares the session's ID: 1 session = 1 knowledge space
        knowledge_space = KnowledgeSpace(
            knowledge_space_id=session_id,
            embedding_provider=self._embedding_provider,
            embedding_model=self._embedding_model,
        )
        self._knowledge_spaces[knowledge_space.id] = knowledge_space
        self._logger.info(f"Knowledge space created: {knowledge_space.id}")

        # Create session with knowledge space
        session = Session(
            system_message=self._system_message,
            memory_strategy=self._memory_strategy(),
            session_id=session_id,
            session_name=session_name,
            knowledge_space_id=knowledge_space.id,
        )
        self._sessions[session.session_id] = session

        # Set as current session if it's the first one or no current session exists
        if self._current_session_id is None:
            self._current_session_id = session.session_id

        self._logger.info(
            f"Session created: {session.session_id} ({session.session_name}) with knowledge space: {knowledge_space.id}"
        )
        return session

    def get_session(self, session_id: str) -> Session | None:
        """
        Retrieve a session by its ID.

        Args:
            session_id: The unique session identifier

        Returns:
            The Session object if found, None otherwise
        """
        return self._sessions.get(session_id)

    def get_current_session(self) -> Session | None:
        """
        Get the current active session.

        Returns:
            The current Session object if exists, None otherwise
        """
        if self._current_session_id is None:
            return None
        return self._sessions.get(self._current_session_id)

    def get_current_session_id(self) -> str | None:
        """
        Get the current session ID.

        Returns:
            The current session ID if exists, None otherwise
        """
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
        else:
            self._logger.warning(f"Session not found: {session_id}")
            return False

    def delete_session(self, session_id: str) -> bool:
        """
        Delete a session by its ID.

        Args:
            session_id: The unique session identifier

        Returns:
            True if the session was deleted, False if it doesn't exist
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
            # Get the first session that is not the one being deleted
            for sid in self._sessions:
                if sid != session_id:
                    self._current_session_id = sid
                    break

        del self._sessions[session_id]
        self._logger.info(f"Session deleted: {session_id}")
        return True

    def list_sessions(self) -> list[dict[str, str]]:
        """
        Get a list of all sessions with ID and name.

        Returns:
            A list of session metadata dictionaries
        """
        return [
            {
                "id": session.session_id,
                "name": session.session_name,
            }
            for session in self._sessions.values()
        ]

    def get_session_count(self) -> int:
        """
        Get the number of sessions.

        Returns:
            The count of sessions
        """
        return len(self._sessions)

    def get_knowledge_space(self, knowledge_space_id: str) -> KnowledgeSpace | None:
        """
        Retrieve a knowledge space by its ID.

        Args:
            knowledge_space_id: The unique knowledge space identifier

        Returns:
            The KnowledgeSpace object if found, None otherwise
        """
        return self._knowledge_spaces.get(knowledge_space_id)

    def get_current_knowledge_space(self) -> KnowledgeSpace | None:
        """
        Get the knowledge space associated with the current session.

        Returns:
            The KnowledgeSpace object if exists, None otherwise
        """
        current_session = self.get_current_session()
        if current_session and current_session.knowledge_space_id:
            return self._knowledge_spaces.get(current_session.knowledge_space_id)
        return None
