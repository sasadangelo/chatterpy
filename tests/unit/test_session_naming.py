# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Characterisation tests: how a session is named from the first message (Chatterpy 0.2.0)."""

import uuid

from chatterpy.conversation.domain.session import Session
from chatterpy.memory.memory import BufferMemoryStrategy


def make_session() -> Session:
    return Session(system_message="You are a helpful assistant.", memory_strategy=BufferMemoryStrategy())


def test_new_session_has_default_name_and_uuid() -> None:
    session = make_session()

    assert session.session_name == "Nuova chat"
    assert uuid.UUID(session.session_id)


def test_short_message_becomes_the_name() -> None:
    session = make_session()

    session.update_name_from_user_message("What is RAG?")

    assert session.session_name == "What is RAG"


def test_whitespace_is_collapsed() -> None:
    session = make_session()

    session.update_name_from_user_message("  Hello\n\tworld   again  ")

    assert session.session_name == "Hello world again"


def test_long_message_is_cut_at_40_characters_with_ellipsis() -> None:
    session = make_session()
    message = "Explain the difference between a vector store and a relational database"

    session.update_name_from_user_message(message)

    assert session.session_name == message[:40].rstrip(" ,.;:!?") + "..."
    assert len(session.session_name) <= 43


def test_blank_message_keeps_the_default_name() -> None:
    session = make_session()

    session.update_name_from_user_message(" \n\t ")

    assert session.session_name == "Nuova chat"


def test_only_the_first_message_names_the_session() -> None:
    session = make_session()

    session.update_name_from_user_message("First question")
    session.update_name_from_user_message("Second question")

    assert session.session_name == "First question"


def test_explicit_name_is_never_replaced() -> None:
    session = Session(system_message="sys", memory_strategy=BufferMemoryStrategy(), session_name="My chat")

    session.update_name_from_user_message("A question")

    assert session.session_name == "My chat"
