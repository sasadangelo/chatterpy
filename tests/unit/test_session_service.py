# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""SessionService: sessions of one interface and the current one (Chatterpy 0.2.0 behaviour)."""

from chatterpy.conversation.application.session_service import SessionService
from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.conversation.domain.message import Message, Role
from tests.unit.fakes import FakeRetrieval


def make_service(retrieval: FakeRetrieval | None = None) -> SessionService:
    return SessionService(system_message="sys", memory_policy=MemoryPolicy(), retrieval=retrieval or FakeRetrieval())


def test_starts_with_one_current_session_and_its_knowledge_space() -> None:
    retrieval = FakeRetrieval()
    service = make_service(retrieval)

    current = service.get_current_session()
    assert service.get_session_count() == 1
    assert current is not None
    assert retrieval.created == [current.session_id]
    assert current.knowledge_space_id == current.session_id


def test_new_session_becomes_current() -> None:
    service = make_service()

    new_id = service.create_session()

    assert service.get_session_id() == new_id
    assert service.get_session_count() == 2


def test_switch_to_unknown_session_fails() -> None:
    service = make_service()
    current = service.get_session_id()

    assert service.switch_session("unknown") is False
    assert service.get_session_id() == current


def test_last_session_cannot_be_deleted() -> None:
    service = make_service()

    assert service.delete_session(str(service.get_session_id())) is False
    assert service.get_session_count() == 1


def test_deleting_the_current_session_selects_another() -> None:
    service = make_service()
    first = str(service.get_session_id())
    second = service.create_session()

    assert service.delete_session(second) is True

    assert service.get_session_id() == first
    assert [s["id"] for s in service.list_sessions()] == [first]


def test_clear_empties_only_the_current_conversation() -> None:
    service = make_service()
    first = service.get_current_session()
    assert first is not None
    first.conversation.add_message(Message(role=Role.USER, content="hello"))
    service.create_session()
    service.get_current_session().conversation.add_message(Message(role=Role.USER, content="hi"))  # type: ignore[union-attr]

    service.clear_conversation()

    assert service.get_message_count() == 0
    assert first.conversation.get_message_count() == 1
