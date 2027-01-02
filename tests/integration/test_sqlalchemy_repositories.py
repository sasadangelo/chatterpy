# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The SQLAlchemy repository adapters on a temporary SQLite file, upgraded by the migrations."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session as DbSession
from sqlalchemy.orm import sessionmaker

from chatterpy import migrations
from chatterpy.conversation.adapters.sqlalchemy_session_repository import SqlAlchemySessionRepositoryAdapter
from chatterpy.conversation.domain.decoding_parameters import DecodingParameters
from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.conversation.domain.message import Message, Role
from chatterpy.conversation.domain.session import Session
from chatterpy.conversation.domain.session_settings import SessionSettings
from chatterpy.core.database import create_database_engine
from chatterpy.knowledge.adapters.sqlalchemy_knowledge_space_repository import (
    SqlAlchemyKnowledgeSpaceRepositoryAdapter,
)
from chatterpy.knowledge.adapters.sqlalchemy_source_repository import SqlAlchemySourceRepositoryAdapter
from chatterpy.knowledge.domain.knowledge_space import Embedding, KnowledgeSpace
from chatterpy.knowledge.domain.source import Source, SourceKind, SourceStatus
from chatterpy.knowledge.ports.source_repository import DuplicateSourceError, UnknownKnowledgeSpaceError
from tests.unit.fakes import SETTINGS

EMBEDDING = Embedding(provider="ollama", model="embeddinggemma-2:570m", vector_size=768, distance_function="Cosine")
POLICY = MemoryPolicy()


@pytest.fixture
def engine(tmp_path: Path) -> Engine:
    engine = create_database_engine(f"sqlite:///{tmp_path / 'chatterpy.db'}")
    migrations.upgrade(engine)
    return engine


@pytest.fixture
def db(engine: Engine) -> sessionmaker[DbSession]:
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def sessions(db: sessionmaker[DbSession]) -> SqlAlchemySessionRepositoryAdapter:
    return SqlAlchemySessionRepositoryAdapter(db, default_settings=SETTINGS, memory_policy=POLICY)


@pytest.fixture
def spaces(db: sessionmaker[DbSession]) -> SqlAlchemyKnowledgeSpaceRepositoryAdapter:
    return SqlAlchemyKnowledgeSpaceRepositoryAdapter(db)


@pytest.fixture
def sources(db: sessionmaker[DbSession]) -> SqlAlchemySourceRepositoryAdapter:
    return SqlAlchemySourceRepositoryAdapter(db)


def session_with(*exchanges: tuple[str, str]) -> Session:
    session = Session(settings=SETTINGS, memory_policy=POLICY)
    for question, answer in exchanges:
        session.conversation.add_message(Message(Role.USER, question))
        session.conversation.add_message(Message(Role.ASSISTANT, answer, metadata={"model": "llama3.1"}))
    return session


def history(session: Session | None) -> list[tuple[Role, str]]:
    assert session is not None
    return [(message.role, message.content) for message in session.conversation.get_full_history()]


def pdf(knowledge_space_id: str, content_hash: str = "h1", name: str = "a.pdf") -> Source:
    return Source(knowledge_space_id, SourceKind.PDF, name=name, location=f"/docs/{name}", content_hash=content_hash)


# --- Sessions and messages ---


def test_a_session_is_restored_with_its_name_and_history_in_order(
    sessions: SqlAlchemySessionRepositoryAdapter, db: sessionmaker[DbSession]
) -> None:
    saved = session_with(("Who is Xenobi?", "A character."), ("Where?", "In the PDF."))
    saved.rename("Xenobi")
    sessions.save(saved)

    # another process: a new adapter on the same database
    loaded = SqlAlchemySessionRepositoryAdapter(db, default_settings=SETTINGS, memory_policy=POLICY).get(saved.id)

    assert loaded is not None
    assert (loaded.id, loaded.name, loaded.knowledge_space_id) == (saved.id, "Xenobi", saved.id)
    assert loaded.created_at == saved.created_at.replace(microsecond=loaded.created_at.microsecond)
    assert history(loaded) == [
        (Role.USER, "Who is Xenobi?"),
        (Role.ASSISTANT, "A character."),
        (Role.USER, "Where?"),
        (Role.ASSISTANT, "In the PDF."),
    ]
    assert loaded.conversation.get_full_history()[1].metadata == {"model": "llama3.1"}


@pytest.mark.parametrize("parameters", [DecodingParameters(0.2, 500, 40, 0.9, 1.1, 8192), DecodingParameters()])
def test_settings_survive_a_restart_and_a_change_of_the_defaults(
    sessions: SqlAlchemySessionRepositoryAdapter, db: sessionmaker[DbSession], parameters: DecodingParameters
) -> None:
    changed, unchanged = session_with(), session_with()
    sessions.save(changed)
    sessions.save(unchanged)
    changed.choose_model("openai", "mistral", parameters)
    changed.change_system_message("Be brief")
    changed.use_documents(False)
    sessions.save(changed)

    # another process, with other defaults
    defaults = SessionSettings("watsonx", "granite", DecodingParameters(temperature=1.5, top_k=5), "Other")
    restarted = SqlAlchemySessionRepositoryAdapter(db, default_settings=defaults, memory_policy=POLICY)

    loaded, other = restarted.get(changed.id), restarted.get(unchanged.id)
    assert loaded is not None and other is not None
    assert loaded.settings == SessionSettings("openai", "mistral", parameters, "Be brief", rag_enabled=False)
    assert other.settings == SETTINGS


def test_saving_the_settings_leaves_the_name_and_the_history_alone(
    sessions: SqlAlchemySessionRepositoryAdapter,
) -> None:
    session = session_with(("q1", "a1"))
    sessions.save(session)
    in_another_window = sessions.get(session.id)
    assert in_another_window is not None
    session.rename("Renamed")
    session.conversation.add_message(Message(Role.USER, "q2"))
    sessions.save(session)

    in_another_window.change_parameter("top_k", 20)
    sessions.save_settings(in_another_window)

    loaded = sessions.get(session.id)
    assert loaded is not None and (loaded.name, loaded.settings.parameters.top_k) == ("Renamed", 20)
    assert history(loaded) == [(Role.USER, "q1"), (Role.ASSISTANT, "a1"), (Role.USER, "q2")]


def test_saving_the_settings_of_a_deleted_session_does_not_add_it(sessions: SqlAlchemySessionRepositoryAdapter) -> None:
    sessions.save_settings(session_with())

    assert sessions.list() == []


def test_timestamps_come_back_in_utc(sessions: SqlAlchemySessionRepositoryAdapter) -> None:
    saved = Session(settings=SETTINGS, memory_policy=POLICY, created_at=datetime(2026, 12, 12, 10, 30, tzinfo=UTC))
    sessions.save(saved)

    loaded = sessions.get(saved.id)

    assert loaded is not None and loaded.created_at == datetime(2026, 12, 12, 10, 30, tzinfo=UTC)


def test_saving_again_adds_only_the_new_messages(sessions: SqlAlchemySessionRepositoryAdapter, engine: Engine) -> None:
    session = session_with(("q1", "a1"))
    sessions.save(session)
    session.conversation.add_message(Message(Role.USER, "q2"))
    session.conversation.add_message(Message(Role.ASSISTANT, "a2"))

    sessions.save(session)
    sessions.save(session)

    assert history(sessions.get(session.id)) == [
        (Role.USER, "q1"),
        (Role.ASSISTANT, "a1"),
        (Role.USER, "q2"),
        (Role.ASSISTANT, "a2"),
    ]
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM messages")).scalar() == 4


def test_a_cleared_history_is_stored_again_from_the_start(sessions: SqlAlchemySessionRepositoryAdapter) -> None:
    session = session_with(("q1", "a1"), ("q2", "a2"))
    sessions.save(session)
    session.conversation.clear_history()
    session.conversation.add_message(Message(Role.USER, "fresh"))

    sessions.save(session)

    assert history(sessions.get(session.id)) == [(Role.USER, "fresh")]


def test_sessions_are_listed_oldest_first(sessions: SqlAlchemySessionRepositoryAdapter) -> None:
    older = Session(settings=SETTINGS, memory_policy=POLICY, created_at=datetime(2026, 1, 1, tzinfo=UTC))
    newer = Session(settings=SETTINGS, memory_policy=POLICY, created_at=datetime(2026, 6, 1, tzinfo=UTC))
    sessions.save(newer)
    sessions.save(older)

    assert [session.id for session in sessions.list()] == [older.id, newer.id]


def test_deleting_a_session_deletes_its_messages(sessions: SqlAlchemySessionRepositoryAdapter, engine: Engine) -> None:
    session = session_with(("q", "a"))
    sessions.save(session)

    assert sessions.delete(session.id) is True
    assert sessions.delete(session.id) is False
    assert sessions.get(session.id) is None
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM messages")).scalar() == 0


def test_unknown_session_is_none(sessions: SqlAlchemySessionRepositoryAdapter) -> None:
    assert sessions.get("unknown") is None


# --- Knowledge spaces and sources ---


def test_a_knowledge_space_is_restored_with_its_embedding(spaces: SqlAlchemyKnowledgeSpaceRepositoryAdapter) -> None:
    space = KnowledgeSpace(knowledge_space_id="123e4567-e89b-12d3-a456-426614174000", embedding=EMBEDDING)
    spaces.add(space)

    loaded = spaces.get(space.id)

    assert loaded is not None
    assert (loaded.name, loaded.vector_collection_name, loaded.embedding) == (
        "Knowledge Space 123e4567",
        "ks_123e4567_e89b_12d3_a456_426614174000",
        EMBEDDING,
    )
    assert spaces.get("unknown") is None


def test_sources_are_listed_per_knowledge_space_with_their_status(
    spaces: SqlAlchemyKnowledgeSpaceRepositoryAdapter, sources: SqlAlchemySourceRepositoryAdapter
) -> None:
    spaces.add(KnowledgeSpace(knowledge_space_id="ks-1", embedding=EMBEDDING))
    spaces.add(KnowledgeSpace(knowledge_space_id="ks-2", embedding=EMBEDDING))
    ready, failed, other = pdf("ks-1", "h1", "a.pdf"), pdf("ks-1", "h2", "b.pdf"), pdf("ks-2", "h1", "a.pdf")
    for source in (ready, failed, other):
        sources.add(source)
    ready.mark_ready(chunk_count=12)
    failed.mark_failed("unreadable")
    sources.save(ready)
    sources.save(failed)

    listed = sources.list("ks-1")

    assert [(s.id, s.name, s.status, s.chunk_count, s.error) for s in listed] == [
        (ready.id, "a.pdf", SourceStatus.READY, 12, None),
        (failed.id, "b.pdf", SourceStatus.FAILED, 0, "unreadable"),
    ]
    assert listed[0].location == "/docs/a.pdf" and listed[0].kind is SourceKind.PDF
    assert [s.id for s in sources.list("ks-2")] == [other.id]


def test_the_same_document_is_refused_unless_the_earlier_one_failed(
    spaces: SqlAlchemyKnowledgeSpaceRepositoryAdapter, sources: SqlAlchemySourceRepositoryAdapter
) -> None:
    spaces.add(KnowledgeSpace(knowledge_space_id="ks-1", embedding=EMBEDDING))
    first = pdf("ks-1", "same")
    sources.add(first)

    with pytest.raises(DuplicateSourceError):
        sources.add(pdf("ks-1", "same", "copy.pdf"))  # still pending

    first.mark_failed("unreadable")
    sources.save(first)
    sources.add(pdf("ks-1", "same"))  # the retry is accepted

    assert len(sources.list("ks-1")) == 2


def test_a_source_needs_an_existing_knowledge_space(sources: SqlAlchemySourceRepositoryAdapter) -> None:
    with pytest.raises(UnknownKnowledgeSpaceError):
        sources.add(pdf("unknown"))


def test_deleting_a_knowledge_space_deletes_its_sources(
    spaces: SqlAlchemyKnowledgeSpaceRepositoryAdapter, sources: SqlAlchemySourceRepositoryAdapter
) -> None:
    spaces.add(KnowledgeSpace(knowledge_space_id="ks-1", embedding=EMBEDDING))
    sources.add(pdf("ks-1"))

    assert spaces.delete("ks-1") is True
    assert spaces.delete("ks-1") is False
    assert sources.list("ks-1") == []
