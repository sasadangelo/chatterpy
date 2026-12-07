# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""AnsweringService: one question in the current session (Chatterpy 0.2.0 behaviour)."""

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from chatterpy.conversation.application.answering_service import AnsweringService
from chatterpy.conversation.application.session_service import SessionService
from chatterpy.memory.memory import BufferMemoryStrategy
from tests.unit.fakes import FakeProtocol, FakeRetrieval


def make(retrieval: FakeRetrieval) -> tuple[AnsweringService, SessionService, FakeProtocol]:
    sessions = SessionService(system_message="sys", memory_strategy=BufferMemoryStrategy, retrieval=retrieval)
    protocol = FakeProtocol(fragments=["Hel", "lo"])
    answering = AnsweringService(protocol=protocol, sessions=sessions, retrieval=retrieval)  # type: ignore[arg-type]
    return answering, sessions, protocol


def test_answer_is_streamed_and_recorded() -> None:
    answering, sessions, _ = make(FakeRetrieval(enabled=False))

    fragments = [chunk.content for chunk in answering.get_answer("What is RAG?")]

    assert fragments == ["Hel", "lo"]
    assert sessions.get_messages() == [HumanMessage(content="What is RAG?"), AIMessage(content="Hello")]


def test_first_question_names_the_session() -> None:
    answering, sessions, _ = make(FakeRetrieval(enabled=False))

    list(answering.get_answer("What is RAG?"))

    assert sessions.list_sessions()[0]["name"] == "What is RAG"


def test_retrieved_context_is_added_before_the_question() -> None:
    retrieval = FakeRetrieval(enabled=True, chunks=["chunk A", "chunk B"])
    answering, sessions, protocol = make(retrieval)
    session_id = str(sessions.get_session_id())

    list(answering.get_answer("question"))

    assert retrieval.questions == [(session_id, "question")]
    context, question, _answer = sessions.get_messages()
    assert isinstance(context, SystemMessage)
    assert "chunk A\nchunk B" in str(context.content)
    assert question == HumanMessage(content="question")
    # the model receives the system message, the context and the question
    assert [type(m) for m in protocol.received[0]] == [SystemMessage, SystemMessage, HumanMessage]


def test_disabled_retrieval_is_not_called() -> None:
    retrieval = FakeRetrieval(enabled=False, chunks=["chunk A"])
    answering, _, _ = make(retrieval)

    list(answering.get_answer("question"))

    assert retrieval.questions == []
