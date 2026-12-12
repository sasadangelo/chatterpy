# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""SessionService: every operation names its session; the selection belongs to the interfaces."""

import pytest

from chatterpy.conversation.adapters.in_memory_session_repository import InMemorySessionRepositoryAdapter
from chatterpy.conversation.application.session_service import SessionNotFoundError, SessionService
from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.conversation.domain.message import Message, Role
from tests.unit.fakes import FakeRetrieval


def make_service(retrieval: FakeRetrieval | None = None) -> SessionService:
    return SessionService(
        system_message="sys",
        memory_policy=MemoryPolicy(),
        sessions=InMemorySessionRepositoryAdapter(),
        retrieval=retrieval or FakeRetrieval(),
    )


def test_starts_with_no_session() -> None:
    assert make_service().list_sessions() == []


def test_new_session_has_a_knowledge_space_with_its_id() -> None:
    retrieval = FakeRetrieval()
    service = make_service(retrieval)

    session = service.create_session()

    assert retrieval.created == [session.id]
    assert session.knowledge_space_id == session.id
    assert service.get_session(session.id) is session


def test_sessions_are_listed_oldest_first() -> None:
    service = make_service()
    first, second = service.create_session(), service.create_session()

    assert [s.id for s in service.list_sessions()] == [first.id, second.id]


def test_unknown_session_is_reported() -> None:
    service = make_service()

    with pytest.raises(SessionNotFoundError):
        service.get_session("unknown")
    with pytest.raises(SessionNotFoundError):
        service.delete_session("unknown")


def test_deleting_a_session_deletes_its_knowledge_space() -> None:
    # known limitation 4: the documents of a deleted session no longer stay on disk
    retrieval = FakeRetrieval()
    service = make_service(retrieval)
    session = service.create_session()

    service.delete_session(session.id)

    assert retrieval.deleted == [session.id]
    assert service.list_sessions() == []


def test_the_last_session_can_be_deleted() -> None:
    # the rule "at least one session" belongs to the interfaces, which create one when the list is empty
    service = make_service()
    only = service.create_session()

    service.delete_session(only.id)

    assert service.list_sessions() == []


def test_clear_empties_only_the_named_conversation() -> None:
    service = make_service()
    first, second = service.create_session(), service.create_session()
    first.conversation.add_message(Message(role=Role.USER, content="hello"))
    second.conversation.add_message(Message(role=Role.USER, content="hi"))

    service.clear_conversation(second.id)

    assert service.get_messages(second.id) == []
    assert [m.content for m in service.get_messages(first.id)] == ["hello"]


def test_rename() -> None:
    service = make_service()
    session = service.create_session()

    service.rename_session(session.id, "Notes on RAG")

    assert service.get_session(session.id).name == "Notes on RAG"
