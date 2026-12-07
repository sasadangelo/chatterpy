# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import re
import uuid

from chatterpy.conversation.domain.conversation import Conversation
from chatterpy.core import LoggerManager
from chatterpy.memory import BaseChatMemoryStrategy


class Session:
    """
    Manages a chat session with a unique identifier.

    This class encapsulates a conversation with a unique session ID,
    preparing the architecture for future multi-conversation support.
    Each session can be associated with a knowledge space for RAG functionality.
    """

    DEFAULT_NAME = "Nuova chat"

    def __init__(
        self,
        system_message: str,
        memory_strategy: BaseChatMemoryStrategy,
        session_id: str | None = None,
        session_name: str | None = None,
        knowledge_space_id: str | None = None,
    ) -> None:
        """
        Initialize a session with a unique ID and conversation.

        Args:
            system_message: The system prompt that defines the AI's behavior
            memory_strategy: Decides which part of the history is sent to the model
            session_id: Optional session ID. If not provided, a new UUID will be generated
            session_name: Optional session name. If not provided, a default name is used
            knowledge_space_id: Optional knowledge space ID for RAG functionality
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._session_id: str = session_id if session_id else str(uuid.uuid4())
        self._session_name: str = session_name if session_name else self.DEFAULT_NAME
        self._knowledge_space_id: str | None = knowledge_space_id
        self._conversation: Conversation = Conversation(system_message=system_message, memory_strategy=memory_strategy)

        self._logger.info(
            f"Session created with ID: {self._session_id}, name: {self._session_name}, "
            f"knowledge_space_id: {self._knowledge_space_id}"
        )

    @property
    def session_id(self) -> str:
        """
        Get the session ID.

        Returns:
            The unique session identifier
        """
        return self._session_id

    @property
    def session_name(self) -> str:
        """
        Get the session name.

        Returns:
            The session display name
        """
        return self._session_name

    @property
    def knowledge_space_id(self) -> str | None:
        """
        Get the knowledge space ID associated with this session.

        Returns:
            The knowledge space ID or None if not set
        """
        return self._knowledge_space_id

    @knowledge_space_id.setter
    def knowledge_space_id(self, value: str | None) -> None:
        """
        Set the knowledge space ID for this session.

        Args:
            value: The knowledge space ID to associate with this session
        """
        self._knowledge_space_id = value
        self._logger.info(f"Session {self._session_id} knowledge_space_id set to: {value}")

    @property
    def conversation(self) -> Conversation:
        """
        Get the conversation associated with this session.

        Returns:
            The Conversation object
        """
        return self._conversation

    def update_name_from_user_message(self, message: str) -> None:
        """
        Update the session name from the first meaningful user message.

        Args:
            message: The user message used to derive the session name
        """
        if self._session_name != self.DEFAULT_NAME:
            return

        cleaned_message: str = re.sub(pattern=r"[\r\n\t]+", repl=" ", string=message)
        cleaned_message = " ".join(cleaned_message.strip().split())
        if not cleaned_message:
            return
        session_name: str = cleaned_message[:40].rstrip(" ,.;:!?")
        if len(cleaned_message) > 40:
            session_name += "..."

        if session_name:
            self._session_name = session_name
            self._logger.info(f"Session {self._session_id} renamed to: {self._session_name}")
