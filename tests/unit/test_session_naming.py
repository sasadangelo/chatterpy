# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""How a session is named: from the first message (Chatterpy 0.2.0 rule), or renamed by its owner."""

import uuid

import pytest

from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.conversation.domain.session import Session
from tests.unit.fakes import SETTINGS


def make_session() -> Session:
    return Session(settings=SETTINGS, memory_policy=MemoryPolicy())


def test_new_session_has_default_name_and_uuid() -> None:
    session = make_session()

    assert session.name == "New chat"
    assert uuid.UUID(session.id)


def test_short_message_becomes_the_name() -> None:
    session = make_session()

    session.name_from_first_message("What is RAG?")

    assert session.name == "What is RAG"


def test_whitespace_is_collapsed() -> None:
    session = make_session()

    session.name_from_first_message("  Hello\n\tworld   again  ")

    assert session.name == "Hello world again"


def test_long_message_is_cut_at_40_characters_with_ellipsis() -> None:
    session = make_session()
    message = "Explain the difference between a vector store and a relational database"

    session.name_from_first_message(message)

    assert session.name == message[:40].rstrip(" ,.;:!?") + "..."
    assert len(session.name) <= 43


def test_blank_message_keeps_the_default_name() -> None:
    session = make_session()

    session.name_from_first_message(" \n\t ")

    assert session.name == "New chat"


def test_only_the_first_message_names_the_session() -> None:
    session = make_session()

    session.name_from_first_message("First question")
    session.name_from_first_message("Second question")

    assert session.name == "First question"


def test_explicit_name_is_never_replaced() -> None:
    session = Session(settings=SETTINGS, memory_policy=MemoryPolicy(), name="My chat")

    session.name_from_first_message("A question")

    assert session.name == "My chat"


def test_rename_uses_the_same_rule() -> None:
    session = make_session()

    session.rename("  My\n  research   notes  ")

    assert session.name == "My research notes"


def test_rename_after_the_first_message() -> None:
    session = make_session()
    session.name_from_first_message("A question")

    session.rename("Chosen")

    assert session.name == "Chosen"


def test_empty_rename_is_refused() -> None:
    session = make_session()

    with pytest.raises(ValueError):
        session.rename(" \t ")

    assert session.name == "New chat"


def test_knowledge_space_has_the_session_id() -> None:
    session = make_session()

    assert session.knowledge_space_id == session.id
