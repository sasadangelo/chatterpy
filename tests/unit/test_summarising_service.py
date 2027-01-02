# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""SummarisingService: the summary the chat model writes of the older messages (Chatterpy 0.2.0 prompt)."""

from chatterpy.conversation.application.summarising_service import SummarisingService
from chatterpy.conversation.domain.message import Message, Role
from chatterpy.model_gateway.ports.chat_model import ChatRole
from tests.unit.fakes import FakeChatModel


def test_summary_of_questions_and_answers() -> None:
    chat_model = FakeChatModel(fragments=[], summary="the summary")
    messages = [Message(Role.USER, "question 1"), Message(Role.ASSISTANT, "answer 1")]

    summary = SummarisingService().summarise(chat_model, messages)

    assert summary.role is Role.SUMMARY
    assert summary.content == "Summary of previous interactions: the summary"
    (prompt,) = chat_model.invoked
    assert [m.role for m in prompt] == [ChatRole.USER]
    assert prompt[0].content.startswith("Summarize the following conversation history concisely in English.")
    assert "Human: question 1\nAI: answer 1" in prompt[0].content
