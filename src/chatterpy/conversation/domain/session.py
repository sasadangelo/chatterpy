# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import re
import uuid
from datetime import UTC, datetime

from chatterpy.conversation.domain.conversation import Conversation
from chatterpy.conversation.domain.memory_policy import MemoryPolicy


class Session:
    """
    One conversation thread, with its name and its knowledge space: the root of the Session aggregate.

    The session owns its Conversation and the rules on its name. Its knowledge space, in the Knowledge context, has
    the same ID, so it is referred to by ID only.
    """

    DEFAULT_NAME = "Nuova chat"
    NAME_LENGTH = 40

    def __init__(
        self,
        system_message: str,
        memory_policy: MemoryPolicy,
        session_id: str | None = None,
        name: str | None = None,
        created_at: datetime | None = None,
    ) -> None:
        """
        Args:
            system_message: The system prompt that defines the AI's behavior
            memory_policy: Decides which part of the history is sent to the model
            session_id: The session ID; a new UUID if not given
            name: The session name; the default name if not given
            created_at: When the session was created; now if not given
        """
        self._id: str = session_id if session_id else str(uuid.uuid4())
        self._name: str = name if name else self.DEFAULT_NAME
        self._created_at: datetime = created_at if created_at else datetime.now(UTC)
        self._conversation: Conversation = Conversation(system_message=system_message, memory_policy=memory_policy)

    @property
    def id(self) -> str:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @property
    def knowledge_space_id(self) -> str:
        """The ID of the session's knowledge space: the same value as the session ID."""
        return self._id

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def conversation(self) -> Conversation:
        return self._conversation

    def name_from_first_message(self, message: str) -> bool:
        """
        Name the session from its first non-empty message, if it still has the default name.

        Whitespace is collapsed, the text is cut at 40 characters plus "..." and trailing punctuation is removed.

        Returns:
            Whether the name changed
        """
        if self._name != self.DEFAULT_NAME:
            return False
        name: str = self._shorten(message)
        if not name:
            return False
        self._name = name
        return True

    def rename(self, name: str) -> None:
        """
        Give the session a name chosen by its owner, shortened by the same rule as the automatic name.

        Raises:
            ValueError: If the name is empty
        """
        shortened: str = self._shorten(name)
        if not shortened:
            raise ValueError("A session name cannot be empty")
        self._name = shortened

    @classmethod
    def _shorten(cls, text: str) -> str:
        cleaned: str = " ".join(re.sub(pattern=r"[\r\n\t]+", repl=" ", string=text).split())
        if not cleaned:
            return ""
        name: str = cleaned[: cls.NAME_LENGTH].rstrip(" ,.;:!?")
        if name and len(cleaned) > cls.NAME_LENGTH:
            name += "..."
        return name
