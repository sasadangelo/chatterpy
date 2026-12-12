# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Translate Conversation's messages into the Model Gateway's."""

from chatterpy.conversation.domain.message import Message, Role
from chatterpy.model_gateway.ports.chat_model import ChatMessage, ChatRole

# Retrieved context and summaries are instructions to the model, so they travel as system messages
_CHAT_ROLES: dict[Role, ChatRole] = {
    Role.USER: ChatRole.USER,
    Role.ASSISTANT: ChatRole.ASSISTANT,
    Role.CONTEXT: ChatRole.SYSTEM,
    Role.SUMMARY: ChatRole.SYSTEM,
}


def to_chat_messages(system_message: str, messages: list[Message]) -> list[ChatMessage]:
    """The prompt for the model: the system message, then the messages in order."""
    return [ChatMessage(role=ChatRole.SYSTEM, content=system_message)] + [
        ChatMessage(role=_CHAT_ROLES[message.role], content=message.content) for message in messages
    ]
