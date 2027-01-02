# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""SessionService: every operation names its session; the selection belongs to the interfaces."""

from typing import Any

import pytest

from chatterpy.conversation.adapters.in_memory_session_repository import InMemorySessionRepositoryAdapter
from chatterpy.conversation.application.session_service import SessionNotFoundError, SessionService
from chatterpy.conversation.domain.decoding_parameters import DecodingParameters
from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.conversation.domain.message import Message, Role
from chatterpy.conversation.domain.session_settings import SessionSettings
from chatterpy.model_gateway.ports.chat_model_factory import ModelUnavailableError
from tests.unit.fakes import SETTINGS, FakeChatModel, FakeChatModelFactory, FakeRetrieval


def make_service(
    retrieval: FakeRetrieval | None = None, chat_models: FakeChatModelFactory | None = None
) -> SessionService:
    return SessionService(
        default_settings=SETTINGS,
        memory_policy=MemoryPolicy(),
        sessions=InMemorySessionRepositoryAdapter(),
        retrieval=retrieval or FakeRetrieval(),
        chat_models=chat_models or FakeChatModelFactory(),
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


def two_models(**options: Any) -> FakeChatModelFactory:
    return FakeChatModelFactory({"m": FakeChatModel([]), "other": FakeChatModel([])}, **options)


def test_a_new_session_starts_with_the_default_settings() -> None:
    assert make_service().create_session().settings == SETTINGS


def test_changing_the_settings_of_a_session_leaves_the_others_alone() -> None:
    service = make_service(chat_models=two_models())
    changed, other = service.create_session(), service.create_session()

    service.choose_model(changed.id, "ollama", "other")
    service.change_parameter(changed.id, "temperature", 0.2)
    service.change_parameter(changed.id, "max_tokens", "300")
    service.change_system_message(changed.id, "  Be brief.\n")
    service.use_documents(changed.id, False)

    assert service.get_session(changed.id).settings == SessionSettings(
        "ollama", "other", DecodingParameters(temperature=0.2, max_tokens=300), "Be brief.", False
    )
    assert service.get_session(other.id).settings == SETTINGS
    assert service.create_session().settings == SETTINGS


def test_a_chosen_model_brings_the_parameters_it_is_configured_with() -> None:
    configured: dict[str, object] = {"top_p": 0.5, "context_size": 4096, "seed": 7}
    service = make_service(chat_models=two_models(parameters={"other": configured}))
    session = service.create_session()
    service.change_parameter(session.id, "max_tokens", 300)

    settings = service.choose_model(session.id, "ollama", "other").settings

    assert settings.parameters == DecodingParameters(top_p=0.5, context_size=4096)


@pytest.mark.parametrize("wrong", [{"temperature": "0,2"}, {"temperature": 3}, {"context_size": -5}])
def test_a_model_configured_with_a_wrong_parameter_is_refused(wrong: dict[str, object]) -> None:
    service = make_service(chat_models=two_models(parameters={"other": wrong}))
    session = service.create_session()

    with pytest.raises(ModelUnavailableError, match="other \\(ollama\\) has a wrong parameter: .* must be"):
        service.choose_model(session.id, "ollama", "other")

    assert service.get_session(session.id).settings == SETTINGS


@pytest.mark.parametrize("model", ["unknown", "other"])
def test_a_model_that_cannot_be_used_is_refused(model: str) -> None:
    service = make_service(chat_models=two_models(broken=("other",)))
    session = service.create_session()

    with pytest.raises(ModelUnavailableError):
        service.choose_model(session.id, "ollama", model)

    assert service.get_session(session.id).settings == SETTINGS


@pytest.mark.parametrize("temperature", [-0.1, 2.1, float("nan")])
def test_a_temperature_out_of_range_is_refused(temperature: float) -> None:
    service = make_service()
    session = service.create_session()

    with pytest.raises(ValueError, match="between 0 and 2"):
        service.change_parameter(session.id, "temperature", temperature)

    assert service.get_session(session.id).settings == SETTINGS


def test_an_empty_system_message_is_refused() -> None:
    service = make_service()
    session = service.create_session()

    with pytest.raises(ValueError, match="cannot be empty"):
        service.change_system_message(session.id, " \n")
