# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import re
import uuid
from dataclasses import replace
from datetime import UTC, datetime

from chatterpy.conversation.domain.conversation import Conversation
from chatterpy.conversation.domain.decoding_parameters import DecodingParameters
from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.conversation.domain.session_settings import SessionSettings


class Session:
    """
    One conversation thread, with its name, its settings and its knowledge space: the root of the Session aggregate.

    The session owns its Conversation and the rules on its name and its settings. Its knowledge space, in the Knowledge
    context, has the same ID, so it is referred to by ID only.
    """

    DEFAULT_NAME = "New chat"
    NAME_LENGTH = 40

    def __init__(
        self,
        settings: SessionSettings,
        memory_policy: MemoryPolicy,
        session_id: str | None = None,
        name: str | None = None,
        created_at: datetime | None = None,
    ) -> None:
        """
        Args:
            settings: The model, its decoding parameters, the system message and whether the documents are used
            memory_policy: Decides which part of the history is sent to the model
            session_id: The session ID; a new UUID if not given
            name: The session name; the default name if not given
            created_at: When the session was created; now if not given
        """
        self._id: str = session_id if session_id else str(uuid.uuid4())
        self._name: str = name if name else self.DEFAULT_NAME
        self._created_at: datetime = created_at if created_at else datetime.now(UTC)
        self._settings: SessionSettings = settings
        self._conversation: Conversation = Conversation(memory_policy=memory_policy)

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
    def settings(self) -> SessionSettings:
        return self._settings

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

    def choose_model(self, provider: str, model: str, parameters: DecodingParameters) -> None:
        """Answer with another model, from the next question, with the parameters that model is configured with."""
        self._settings = replace(self._settings, provider=provider, model=model, parameters=parameters)

    def change_parameter(self, name: str, value: object) -> None:
        """
        Change one of the decoding parameters, for example the temperature, to make the answers more or less creative.

        Raises:
            ValueError: If there is no parameter with this name, or it does not accept the value
        """
        self._settings = replace(self._settings, parameters=self._settings.parameters.with_value(name, value))

    def change_system_message(self, system_message: str) -> None:
        """
        Give the model other instructions.

        Raises:
            ValueError: If the system message is empty
        """
        cleaned: str = system_message.strip()
        if not cleaned:
            raise ValueError("The system message cannot be empty")
        self._settings = replace(self._settings, system_message=cleaned)

    def use_documents(self, enabled: bool) -> None:
        """Choose whether the answers use the session's documents, which stay in its knowledge space either way."""
        self._settings = replace(self._settings, rag_enabled=enabled)

    @classmethod
    def _shorten(cls, text: str) -> str:
        cleaned: str = " ".join(re.sub(pattern=r"[\r\n\t]+", repl=" ", string=text).split())
        if not cleaned:
            return ""
        name: str = cleaned[: cls.NAME_LENGTH].rstrip(" ,.;:!?")
        if name and len(cleaned) > cls.NAME_LENGTH:
            name += "..."
        return name
