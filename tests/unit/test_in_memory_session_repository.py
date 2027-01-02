# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""InMemorySessionRepositoryAdapter: the behaviour every SessionRepositoryPort adapter must have."""

from datetime import UTC, datetime, timedelta

from chatterpy.conversation.adapters.in_memory_session_repository import InMemorySessionRepositoryAdapter
from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.conversation.domain.session import Session
from tests.unit.fakes import SETTINGS

NOW = datetime(2026, 12, 12, tzinfo=UTC)


def session(minutes: int) -> Session:
    return Session(settings=SETTINGS, memory_policy=MemoryPolicy(), created_at=NOW + timedelta(minutes=minutes))


def test_save_get_list_delete() -> None:
    repository = InMemorySessionRepositoryAdapter()
    newer, older = session(5), session(1)

    repository.save(newer)
    repository.save(older)

    assert repository.get(newer.id) is newer
    assert repository.list() == [older, newer]
    assert repository.delete(older.id) is True
    assert repository.delete(older.id) is False
    assert repository.get(older.id) is None


def test_saving_again_keeps_one_session() -> None:
    repository = InMemorySessionRepositoryAdapter()
    first = session(0)
    repository.save(first)

    first.rename("Renamed")
    repository.save(first)

    assert [s.name for s in repository.list()] == ["Renamed"]


def test_settings_are_saved_only_for_a_session_that_is_still_there() -> None:
    repository = InMemorySessionRepositoryAdapter()
    kept, deleted = session(0), session(1)
    repository.save(kept)

    kept.change_parameter("top_k", 20)
    repository.save_settings(kept)
    repository.save_settings(deleted)

    assert repository.list() == [kept]
    assert repository.list()[0].settings.parameters.top_k == 20
