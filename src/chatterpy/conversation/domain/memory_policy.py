# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from dataclasses import dataclass
from enum import Enum

from chatterpy.conversation.domain.message import Message, Role


class MemoryKind(Enum):
    """How much of the history the model receives."""

    BUFFER = "buffer"  # all of it
    WINDOW = "window"  # the last exchanges
    SUMMARY = "summary"  # a summary of the older messages, then the last exchange


@dataclass(frozen=True)
class MemoryPolicy:
    """
    Which part of a history the model receives.

    The policy only chooses messages; writing a summary needs a chat model, so it is done by the SummarisingService.
    """

    kind: MemoryKind = MemoryKind.BUFFER
    window_size: int = 10  # exchanges (a question and its answer), for WINDOW

    # SUMMARY: histories this long or shorter are sent whole; longer ones keep this many messages after the summary
    SUMMARY_THRESHOLD = 4
    SUMMARY_KEEP = 2

    def select(self, history: list[Message]) -> tuple[list[Message], list[Message]]:
        """
        Split a history into the messages to summarise and the messages to send as they are.

        Args:
            history: The conversation, oldest first, ending with the current question

        Returns:
            (to summarise, to keep); the first list is empty unless the policy is SUMMARY and the history is long
        """
        if self.kind is MemoryKind.WINDOW:
            return [], self._window(history)
        if self.kind is MemoryKind.SUMMARY and len(history) > self.SUMMARY_THRESHOLD:
            return history[: -self.SUMMARY_KEEP], history[-self.SUMMARY_KEEP :]
        return [], list(history)

    def _window(self, history: list[Message]) -> list[Message]:
        """The last window_size exchanges, starting on a question."""
        recent: list[Message] = history[-self.window_size * 2 :] if self.window_size > 0 else []
        first_question: int = next((i for i, m in enumerate(recent) if m.role is Role.USER), len(recent))
        return recent[first_question:]
