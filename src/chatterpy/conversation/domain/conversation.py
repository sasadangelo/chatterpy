# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.conversation.domain.message import Message, Role


class Conversation:
    """The history of one session: questions and answers, and the policy that chooses what the model receives."""

    def __init__(self, system_message: str, memory_policy: MemoryPolicy) -> None:
        """
        Args:
            system_message: The system prompt that defines the AI's behavior
            memory_policy: Decides which part of the history is sent to the model
        """
        self._system_message: str = system_message
        self._memory_policy: MemoryPolicy = memory_policy
        self._history: list[Message] = []

    @property
    def system_message(self) -> str:
        return self._system_message

    @property
    def memory_policy(self) -> MemoryPolicy:
        return self._memory_policy

    def add_message(self, message: Message) -> None:
        """
        Add a question or an answer to the history.

        Raises:
            ValueError: For retrieved context or summaries, which belong to one prompt only
        """
        if message.role not in (Role.USER, Role.ASSISTANT):
            raise ValueError(f"Only questions and answers are stored in the history, not {message.role.value}")
        self._history.append(message)

    def get_full_history(self) -> list[Message]:
        """The complete history, oldest first."""
        return self._history.copy()

    def clear_history(self) -> None:
        """Clear the history (the system message stays)."""
        self._history.clear()

    def get_message_count(self) -> int:
        """The number of messages in the history."""
        return len(self._history)
