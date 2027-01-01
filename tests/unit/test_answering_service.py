# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""AnsweringService: one question in a named session."""

import pytest

from chatterpy.conversation.adapters.in_memory_session_repository import InMemorySessionRepositoryAdapter
from chatterpy.conversation.application.answering_service import CONTEXT_PREAMBLE, AnsweringService
from chatterpy.conversation.application.session_service import SessionNotFoundError, SessionService
from chatterpy.conversation.application.summarising_service import SummarisingService
from chatterpy.conversation.domain.memory_policy import MemoryKind, MemoryPolicy
from chatterpy.conversation.domain.message import Role
from chatterpy.conversation.ports.retrieval import RetrievalPort
from chatterpy.knowledge.application.retrieval_service import RetrievalService
from chatterpy.model_gateway.ports.chat_model import ChatRole
from tests.unit.fakes import (
    EMBEDDING,
    FakeChatModel,
    FakeRetrieval,
    InMemoryKnowledgeSpaceRepository,
    InMemoryVectorStore,
)


class Chat:
    """An AnsweringService and a SessionService on one repository, with one session to ask in."""

    def __init__(self, retrieval: RetrievalPort, policy: MemoryPolicy | None = None) -> None:
        repository = InMemorySessionRepositoryAdapter()
        self.sessions = SessionService(
            system_message="sys", memory_policy=policy or MemoryPolicy(), sessions=repository, retrieval=retrieval
        )
        self.chat_model = FakeChatModel(fragments=["Hel", "lo"])
        self.answering = AnsweringService(
            chat_model=self.chat_model,
            sessions=repository,
            retrieval=retrieval,
            summarising=SummarisingService(self.chat_model),
        )
        self.session_id = self.sessions.create_session().id

    def ask(self, question: str) -> list[str]:
        return list(self.answering.get_answer(self.session_id, question))

    def stored(self) -> list[tuple[Role, str]]:
        return [(m.role, m.content) for m in self.sessions.get_messages(self.session_id)]


def test_answer_is_streamed_and_recorded() -> None:
    chat = Chat(FakeRetrieval(enabled=False))

    assert chat.ask("What is RAG?") == ["Hel", "lo"]
    assert chat.stored() == [(Role.USER, "What is RAG?"), (Role.ASSISTANT, "Hello")]


def test_first_question_names_the_session() -> None:
    chat = Chat(FakeRetrieval(enabled=False))

    chat.ask("What is RAG?")

    assert chat.sessions.get_session(chat.session_id).name == "What is RAG"


def test_questions_go_to_the_named_session_only() -> None:
    chat = Chat(FakeRetrieval(enabled=False))
    other = chat.sessions.create_session().id

    chat.ask("in the first")

    assert chat.sessions.get_messages(other) == []


def test_unknown_session_is_reported() -> None:
    chat = Chat(FakeRetrieval(enabled=False))

    with pytest.raises(SessionNotFoundError):
        list(chat.answering.get_answer("unknown", "question"))


def test_model_receives_system_message_history_and_question() -> None:
    chat = Chat(FakeRetrieval(enabled=False))

    chat.ask("first")
    chat.ask("second")

    assert [(m.role, m.content) for m in chat.chat_model.streamed[1]] == [
        (ChatRole.SYSTEM, "sys"),
        (ChatRole.USER, "first"),
        (ChatRole.ASSISTANT, "Hello"),
        (ChatRole.USER, "second"),
    ]


def test_retrieved_context_is_sent_before_the_question_and_not_stored() -> None:
    retrieval = FakeRetrieval(enabled=True, chunks=["chunk A", "chunk B"])
    chat = Chat(retrieval)

    chat.ask("question")

    assert retrieval.questions == [(chat.session_id, "question")]
    system, context, question = chat.chat_model.streamed[0]
    assert (system.role, context.role, question.role) == (ChatRole.SYSTEM, ChatRole.SYSTEM, ChatRole.USER)
    assert context.content == f"{CONTEXT_PREAMBLE}\n\nchunk A\nchunk B"
    assert "documents the user added" in context.content  # the model must not take it for the user's words
    # known limitation 1: the context is for this question only
    assert chat.stored() == [(Role.USER, "question"), (Role.ASSISTANT, "Hello")]


def test_only_a_question_close_to_the_documents_gets_their_excerpts() -> None:
    store = InMemoryVectorStore()
    retrieval = RetrievalService(
        enabled=True,
        embedding=EMBEDDING,
        knowledge_spaces=InMemoryKnowledgeSpaceRepository(),
        vector_store=store,
        top_k_chunks=10,
        min_relevance_score=0.5,
    )
    chat = Chat(retrieval)
    space = retrieval.get_knowledge_space(chat.session_id)
    assert space is not None
    retrieval.store_chunks(space, ["chunk A", "chunk B"], source_id="s1")

    store.scores = {"chunk A": 0.3, "chunk B": 0.2}
    chat.ask("hello")
    store.scores = {"chunk A": 0.8, "chunk B": 0.2}
    chat.ask("about A")

    greeting, question = chat.chat_model.streamed
    assert [(m.role, m.content) for m in greeting] == [(ChatRole.SYSTEM, "sys"), (ChatRole.USER, "hello")]
    assert question[-2].content == f"{CONTEXT_PREAMBLE}\n\nchunk A"


def test_old_contexts_are_not_sent_again() -> None:
    chat = Chat(FakeRetrieval(enabled=True, chunks=["chunk"]))

    chat.ask("first")
    chat.ask("second")

    second_prompt = chat.chat_model.streamed[1]
    assert sum(CONTEXT_PREAMBLE in m.content for m in second_prompt) == 1
    assert second_prompt[-2].content.startswith(CONTEXT_PREAMBLE)


def test_disabled_retrieval_is_not_called() -> None:
    retrieval = FakeRetrieval(enabled=False, chunks=["chunk A"])
    chat = Chat(retrieval)

    chat.ask("question")

    assert retrieval.questions == []


def test_summary_policy_sends_a_summary_and_the_last_exchange() -> None:
    chat = Chat(FakeRetrieval(enabled=False), MemoryPolicy(MemoryKind.SUMMARY))

    for question in ["q1", "q2", "q3"]:
        chat.ask(question)

    # history at the third question: q1 a1 q2 a2 q3 -> summary of q1 a1 q2, then a2 and q3
    prompt = chat.chat_model.streamed[2]
    assert [m.role for m in prompt] == [ChatRole.SYSTEM, ChatRole.SYSTEM, ChatRole.ASSISTANT, ChatRole.USER]
    assert prompt[1].content == "Summary of previous interactions: the summary"
    assert len(chat.chat_model.invoked) == 1
