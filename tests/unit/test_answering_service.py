# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""AnsweringService: one question in the current session."""

from chatterpy.conversation.application.answering_service import AnsweringService
from chatterpy.conversation.application.session_service import SessionService
from chatterpy.conversation.application.summarising_service import SummarisingService
from chatterpy.conversation.domain.memory_policy import MemoryKind, MemoryPolicy
from chatterpy.conversation.domain.message import Role
from chatterpy.model_gateway.ports.chat_model import ChatRole
from tests.unit.fakes import FakeChatModel, FakeRetrieval


def make(
    retrieval: FakeRetrieval, policy: MemoryPolicy | None = None
) -> tuple[AnsweringService, SessionService, FakeChatModel]:
    sessions = SessionService(system_message="sys", memory_policy=policy or MemoryPolicy(), retrieval=retrieval)
    chat_model = FakeChatModel(fragments=["Hel", "lo"])
    answering = AnsweringService(
        chat_model=chat_model, sessions=sessions, retrieval=retrieval, summarising=SummarisingService(chat_model)
    )
    return answering, sessions, chat_model


def stored(sessions: SessionService) -> list[tuple[Role, str]]:
    return [(m.role, m.content) for m in sessions.get_messages()]


def test_answer_is_streamed_and_recorded() -> None:
    answering, sessions, _ = make(FakeRetrieval(enabled=False))

    fragments = list(answering.get_answer("What is RAG?"))

    assert fragments == ["Hel", "lo"]
    assert stored(sessions) == [(Role.USER, "What is RAG?"), (Role.ASSISTANT, "Hello")]


def test_first_question_names_the_session() -> None:
    answering, sessions, _ = make(FakeRetrieval(enabled=False))

    list(answering.get_answer("What is RAG?"))

    assert sessions.list_sessions()[0]["name"] == "What is RAG"


def test_model_receives_system_message_history_and_question() -> None:
    answering, _, chat_model = make(FakeRetrieval(enabled=False))

    list(answering.get_answer("first"))
    list(answering.get_answer("second"))

    prompt = chat_model.streamed[1]
    assert [(m.role, m.content) for m in prompt] == [
        (ChatRole.SYSTEM, "sys"),
        (ChatRole.USER, "first"),
        (ChatRole.ASSISTANT, "Hello"),
        (ChatRole.USER, "second"),
    ]


def test_retrieved_context_is_sent_before_the_question_and_not_stored() -> None:
    retrieval = FakeRetrieval(enabled=True, chunks=["chunk A", "chunk B"])
    answering, sessions, chat_model = make(retrieval)
    session_id = str(sessions.get_session_id())

    list(answering.get_answer("question"))

    assert retrieval.questions == [(session_id, "question")]
    system, context, question = chat_model.streamed[0]
    assert (system.role, context.role, question.role) == (ChatRole.SYSTEM, ChatRole.SYSTEM, ChatRole.USER)
    assert "chunk A\nchunk B" in context.content
    # known limitation 1: the context is for this question only
    assert stored(sessions) == [(Role.USER, "question"), (Role.ASSISTANT, "Hello")]


def test_old_contexts_are_not_sent_again() -> None:
    answering, _, chat_model = make(FakeRetrieval(enabled=True, chunks=["chunk"]))

    list(answering.get_answer("first"))
    list(answering.get_answer("second"))

    second_prompt = chat_model.streamed[1]
    assert sum("RELEVANT CONTEXT" in m.content for m in second_prompt) == 1
    assert second_prompt[-2].content.startswith("RELEVANT CONTEXT")


def test_disabled_retrieval_is_not_called() -> None:
    retrieval = FakeRetrieval(enabled=False, chunks=["chunk A"])
    answering, _, _ = make(retrieval)

    list(answering.get_answer("question"))

    assert retrieval.questions == []


def test_summary_policy_sends_a_summary_and_the_last_exchange() -> None:
    answering, _, chat_model = make(FakeRetrieval(enabled=False), MemoryPolicy(MemoryKind.SUMMARY))

    for question in ["q1", "q2", "q3"]:
        list(answering.get_answer(question))

    # history at the third question: q1 a1 q2 a2 q3 -> summary of q1 a1 q2, then a2 and q3
    prompt = chat_model.streamed[2]
    assert [m.role for m in prompt] == [ChatRole.SYSTEM, ChatRole.SYSTEM, ChatRole.ASSISTANT, ChatRole.USER]
    assert prompt[1].content == "Summary of previous interactions: the summary"
    assert len(chat_model.invoked) == 1
