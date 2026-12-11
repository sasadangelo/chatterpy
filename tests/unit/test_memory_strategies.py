# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Characterisation tests: which messages each memory strategy sends to the model (Chatterpy 0.2.0)."""

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from chatterpy.memory.memory import BufferMemoryStrategy, SummaryMemoryStrategy, WindowMemoryStrategy

SYSTEM = SystemMessage(content="You are a helpful assistant.")


def history(exchanges: int) -> list[BaseMessage]:
    messages: list[BaseMessage] = []
    for i in range(1, exchanges + 1):
        messages += [HumanMessage(content=f"question {i}"), AIMessage(content=f"answer {i}")]
    return messages


class FakeChatModel:
    """Stands in for a ChatModelPort: records the prompts and returns a fixed summary."""

    def __init__(self) -> None:
        self.prompts: list[list[BaseMessage]] = []

    def invoke(self, messages: list[BaseMessage]) -> AIMessage:
        self.prompts.append(messages)
        return AIMessage(content="the summary")


def test_buffer_sends_system_message_and_whole_history() -> None:
    messages = history(3)

    result = BufferMemoryStrategy().process_messages(SYSTEM, messages)

    assert result == [SYSTEM, *messages]


def test_window_keeps_the_last_n_exchanges() -> None:
    messages = history(3)

    result = WindowMemoryStrategy(window=2).process_messages(SYSTEM, messages)

    assert result == [SYSTEM, *messages[-4:]]
    assert isinstance(result[1], HumanMessage)


def test_window_larger_than_history_keeps_everything() -> None:
    messages = history(2)

    result = WindowMemoryStrategy(window=10).process_messages(SYSTEM, messages)

    assert result == [SYSTEM, *messages]


def test_summary_does_not_call_the_model_for_four_messages_or_fewer() -> None:
    chat_model = FakeChatModel()
    messages = history(2)

    result = SummaryMemoryStrategy(chat_model=chat_model).process_messages(SYSTEM, messages)  # type: ignore[arg-type]

    assert result == [SYSTEM, *messages]
    assert chat_model.prompts == []


def test_summary_replaces_older_messages_and_keeps_the_last_exchange() -> None:
    chat_model = FakeChatModel()
    messages = history(3)

    result = SummaryMemoryStrategy(chat_model=chat_model).process_messages(SYSTEM, messages)  # type: ignore[arg-type]

    assert result[0] == SYSTEM
    assert result[1] == SystemMessage(content="Summary of previous interactions: the summary")
    assert result[2:] == messages[-2:]
    assert len(chat_model.prompts) == 1
    prompt = str(chat_model.prompts[0][0].content)
    assert "question 1" in prompt and "answer 2" in prompt
    assert "question 3" not in prompt
