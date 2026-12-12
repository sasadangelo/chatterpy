# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Which messages each memory policy sends to the model (the strategies of Chatterpy 0.2.0)."""

import pytest

from chatterpy import bootstrap
from chatterpy.conversation.domain.memory_policy import MemoryKind, MemoryPolicy
from chatterpy.conversation.domain.message import Message, Role
from chatterpy.core import MemoryConfig, MemoryType


def history(exchanges: int) -> list[Message]:
    messages: list[Message] = []
    for i in range(1, exchanges + 1):
        messages += [Message(Role.USER, f"question {i}"), Message(Role.ASSISTANT, f"answer {i}")]
    return messages


def test_buffer_keeps_the_whole_history() -> None:
    messages = history(3)

    assert MemoryPolicy(MemoryKind.BUFFER).select(messages) == ([], messages)


def test_window_keeps_the_last_n_exchanges() -> None:
    messages = history(3)

    to_summarise, kept = MemoryPolicy(MemoryKind.WINDOW, window_size=2).select(messages)

    assert to_summarise == []
    assert kept == messages[-4:]
    assert kept[0].role is Role.USER


def test_window_starts_on_a_question() -> None:
    # the current question is the last message: the window of 2 messages drops the answer before it
    messages = [*history(2), Message(Role.USER, "question 3")]

    _, kept = MemoryPolicy(MemoryKind.WINDOW, window_size=1).select(messages)

    assert [m.content for m in kept] == ["question 3"]


def test_window_larger_than_history_keeps_everything() -> None:
    messages = history(2)

    assert MemoryPolicy(MemoryKind.WINDOW, window_size=10).select(messages) == ([], messages)


def test_summary_sends_four_messages_or_fewer_as_they_are() -> None:
    messages = history(2)

    assert MemoryPolicy(MemoryKind.SUMMARY).select(messages) == ([], messages)


def test_summary_summarises_all_but_the_last_two_messages() -> None:
    messages = history(3)

    to_summarise, kept = MemoryPolicy(MemoryKind.SUMMARY).select(messages)

    assert to_summarise == messages[:-2]
    assert kept == messages[-2:]


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        (MemoryConfig(chat_history=MemoryType.BUFFER), MemoryPolicy(MemoryKind.BUFFER)),
        (MemoryConfig(chat_history=MemoryType.WINDOW, chat_history_window=3), MemoryPolicy(MemoryKind.WINDOW, 3)),
        (MemoryConfig(chat_history=MemoryType.WINDOW), MemoryPolicy(MemoryKind.WINDOW, 10)),
        (MemoryConfig(chat_history=MemoryType.SUMMARY), MemoryPolicy(MemoryKind.SUMMARY)),
    ],
)
def test_policy_from_the_settings(config: MemoryConfig, expected: MemoryPolicy) -> None:
    assert bootstrap.memory_policy(config) == expected
