# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from chatterpy.conversation.domain.message import Message, Role
from chatterpy.model_gateway.ports.chat_model import ChatMessage, ChatModelPort, ChatRole

_SPEAKERS: dict[Role, str] = {Role.USER: "Human", Role.ASSISTANT: "AI"}


class SummarisingService:
    """Replaces the older part of a history with a summary written by the chat model."""

    def __init__(self, chat_model: ChatModelPort) -> None:
        self._chat_model: ChatModelPort = chat_model

    def summarise(self, messages: list[Message]) -> Message:
        """A summary message of the given questions and answers."""
        transcript: str = "\n".join(f"{_SPEAKERS[m.role]}: {m.content}" for m in messages)
        # Explicitly request a summary in English
        prompt: str = (
            "Summarize the following conversation history concisely in English. "
            f"Focus on key facts and context: {transcript}"
        )
        summary: ChatMessage = self._chat_model.invoke([ChatMessage(role=ChatRole.USER, content=prompt)])
        return Message(role=Role.SUMMARY, content=f"Summary of previous interactions: {summary.content}")
