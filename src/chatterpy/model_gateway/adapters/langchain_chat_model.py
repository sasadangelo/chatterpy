# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Iterator

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from chatterpy.model_gateway.domain.chat_message import ChatMessage, ChatRole

_TO_LANGCHAIN: dict[ChatRole, type[BaseMessage]] = {
    ChatRole.SYSTEM: SystemMessage,
    ChatRole.USER: HumanMessage,
    ChatRole.ASSISTANT: AIMessage,
}


def to_langchain(messages: list[ChatMessage]) -> list[BaseMessage]:
    """The Model Gateway's messages as LangChain messages."""
    return [_TO_LANGCHAIN[message.role](content=message.content) for message in messages]


class LangChainChatModelAdapter:
    """
    ChatModelPort on any LangChain chat model: converts the messages both ways.

    The provider adapters build the LangChain model for their provider and inherit the rest.
    """

    def __init__(self, model: BaseChatModel) -> None:
        self._model: BaseChatModel = model

    def invoke(self, messages: list[ChatMessage]) -> ChatMessage:
        answer: AIMessage = self._model.invoke(input=to_langchain(messages))
        return ChatMessage(role=ChatRole.ASSISTANT, content=answer.text)

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        for chunk in self._model.stream(input=to_langchain(messages)):
            if chunk.text:
                yield chunk.text
