# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The memory factory builds the strategy named in the settings."""

import pytest

from chatterpy.core import MemoryConfig, MemoryType
from chatterpy.memory.memory import BufferMemoryStrategy, SummaryMemoryStrategy, WindowMemoryStrategy
from chatterpy.memory.memory_factory import MemoryFactory

CHAT_MODEL = object()  # the factory only hands it to the summary strategy


def test_buffer() -> None:
    strategy = MemoryFactory.get_memory(MemoryConfig(chat_history=MemoryType.BUFFER), CHAT_MODEL)  # type: ignore[arg-type]

    assert isinstance(strategy, BufferMemoryStrategy)


@pytest.mark.parametrize(("configured", "expected"), [(3, 3), (None, 10)])
def test_window_size_defaults_to_10(configured: int | None, expected: int) -> None:
    config = MemoryConfig(chat_history=MemoryType.WINDOW, chat_history_window=configured)

    strategy = MemoryFactory.get_memory(config, CHAT_MODEL)  # type: ignore[arg-type]

    assert isinstance(strategy, WindowMemoryStrategy)
    assert strategy._window == expected


def test_summary_uses_the_given_chat_model() -> None:
    strategy = MemoryFactory.get_memory(MemoryConfig(chat_history=MemoryType.SUMMARY), CHAT_MODEL)  # type: ignore[arg-type]

    assert isinstance(strategy, SummaryMemoryStrategy)
    assert strategy._chat_model is CHAT_MODEL
