# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import pytest

from chatterpy.memory.memory import BufferMemoryStrategy
from chatterpy.memory.memory_factory import MemoryFactory


@pytest.fixture
def buffer_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make every new Conversation use the buffer strategy, whatever config.yaml says."""
    monkeypatch.setattr(MemoryFactory, "get_memory", staticmethod(lambda: BufferMemoryStrategy()))
