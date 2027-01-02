# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The migrations create the schema of docs/db-design.md and match the tables declared in the adapters."""

from dataclasses import replace
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from chatterpy import migrations
from chatterpy.conversation.adapters.sqlalchemy_session_repository import SqlAlchemySessionRepositoryAdapter
from chatterpy.conversation.application.session_service import SessionService
from chatterpy.conversation.domain.decoding_parameters import DecodingParameters
from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.conversation.domain.session_settings import SessionSettings
from chatterpy.core.database import create_database_engine, schema_change
from tests.unit.fakes import SETTINGS, FakeChatModelFactory, FakeRetrieval


def upgraded(tmp_path: Path) -> Engine:
    engine = create_database_engine(f"sqlite:///{tmp_path / 'chatterpy.db'}")
    migrations.upgrade(engine)
    return engine


def migrate(engine: Engine, revision: str, down: bool = False) -> None:
    config = migrations.alembic_config()
    with schema_change(engine) as connection:
        config.attributes["connection"] = connection
        (command.downgrade if down else command.upgrade)(config, revision)


def database_of_version_0_5(tmp_path: Path) -> Engine:
    """Revision 0001, with a session still called "Nuova chat" and a named one, which has a message."""
    engine = create_database_engine(f"sqlite:///{tmp_path / 'chatterpy.db'}")
    migrate(engine, "0001")
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO sessions (public_id, name, knowledge_space_id) "
                "VALUES ('s-unnamed', 'Nuova chat', 's-unnamed'), ('s-named', 'What is RAG', 's-named')"
            )
        )
        connection.execute(text("INSERT INTO messages (session_id, role, content) VALUES (2, 'user', 'What is RAG?')"))
    return engine


def session_repository(engine: Engine, defaults: SessionSettings = SETTINGS) -> SqlAlchemySessionRepositoryAdapter:
    return SqlAlchemySessionRepositoryAdapter(
        sessionmaker(bind=engine, expire_on_commit=False), default_settings=defaults, memory_policy=MemoryPolicy()
    )


def test_an_empty_database_gets_every_table(tmp_path: Path) -> None:
    engine = upgraded(tmp_path)

    assert set(inspect(engine).get_table_names()) == {
        "alembic_version",
        "sessions",
        "messages",
        "knowledge_spaces",
        "sources",
    }


def test_upgrading_twice_changes_nothing(tmp_path: Path) -> None:
    engine = upgraded(tmp_path)

    migrations.upgrade(engine)

    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0004"


def test_the_migrations_match_the_tables_of_the_adapters(tmp_path: Path) -> None:
    engine = upgraded(tmp_path)

    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        differences = compare_metadata(context, migrations.TARGET_METADATA)  # type: ignore[arg-type]

    assert differences == []


def test_connections_enforce_foreign_keys_and_use_wal(tmp_path: Path) -> None:
    engine = upgraded(tmp_path)

    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert connection.execute(text("PRAGMA journal_mode")).scalar() == "wal"


def test_an_old_session_with_the_italian_default_name_is_named_from_its_first_message(tmp_path: Path) -> None:
    engine = database_of_version_0_5(tmp_path)

    migrations.upgrade(engine)

    sessions = session_repository(engine)
    session = sessions.get("s-unnamed")
    assert session is not None and session.name == "New chat"
    assert session.name_from_first_message("Who was Robinson Crusoe?") is True
    sessions.save(session)
    assert [session.name for session in sessions.list()] == ["Who was Robinson Crusoe", "What is RAG"]


def test_changing_the_sessions_table_keeps_the_messages(tmp_path: Path) -> None:
    # SQLite copies the table and drops the old one, which deletes the messages if foreign keys are on
    engine = database_of_version_0_5(tmp_path)

    migrations.upgrade(engine)

    session = session_repository(engine).get("s-named")
    assert session is not None
    assert [message.content for message in session.conversation.get_full_history()] == ["What is RAG?"]
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_key_check")).all() == []
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_the_default_name_in_the_database_is_the_one_of_the_domain(tmp_path: Path) -> None:
    engine = upgraded(tmp_path)

    with engine.begin() as connection:
        connection.execute(text("INSERT INTO sessions (public_id, knowledge_space_id) VALUES ('s', 's')"))
        assert connection.execute(text("SELECT name FROM sessions")).scalar() == "New chat"


def test_the_default_name_can_be_downgraded(tmp_path: Path) -> None:
    engine = database_of_version_0_5(tmp_path)
    migrations.upgrade(engine)

    migrate(engine, "0001", down=True)

    with engine.connect() as connection:
        assert connection.execute(text("SELECT name FROM sessions ORDER BY id")).scalars().all() == [
            "Nuova chat",
            "What is RAG",
        ]
        assert connection.execute(text("SELECT count(*) FROM messages")).scalar() == 1


def stored_settings(engine: Engine) -> list[tuple[object, ...]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT provider, model, system_message, rag_enabled, temperature, max_tokens, top_k, top_p, "
                "repeat_penalty, context_size FROM sessions ORDER BY id"
            )
        )
        return [tuple(row) for row in rows]


def test_existing_sessions_follow_the_defaults_until_their_settings_change(tmp_path: Path) -> None:
    engine = database_of_version_0_5(tmp_path)
    migrations.upgrade(engine)
    sessions = session_repository(engine)

    session = sessions.get("s-named")
    assert session is not None and session.settings == SETTINGS
    session.rename("Renamed")
    sessions.save(session)
    assert stored_settings(engine) == [(None,) * 10] * 2  # saving the session does not freeze the defaults

    new_defaults = replace(SETTINGS, model="newer")
    sessions = session_repository(engine, new_defaults)
    session = sessions.get("s-named")
    assert session is not None and session.settings == new_defaults
    session.change_parameter("top_k", 20)
    sessions.save(session)
    stored = ("ollama", "newer", "sys", 1, 0.9, None, 20, None, None, None)
    assert stored_settings(engine) == [(None,) * 10, stored]


ALL_DEFAULTS = replace(SETTINGS, parameters=DecodingParameters(0.9, 500, 40, 0.8, 1.1, 8192))


@pytest.mark.parametrize(
    ("operation", "arguments"),
    [
        ("choose_model", ("ollama", "m")),
        *[("change_parameter", parameter) for parameter in ALL_DEFAULTS.parameters.as_dict().items()],
        ("change_system_message", ("sys",)),
        ("use_documents", (True,)),
    ],
)
def test_a_setting_changed_to_the_value_of_its_default_is_stored_with_all_the_others(
    tmp_path: Path, operation: str, arguments: tuple[object, ...]
) -> None:
    engine = database_of_version_0_5(tmp_path)
    migrations.upgrade(engine)
    configured: dict[str, object] = dict(ALL_DEFAULTS.parameters.as_dict())
    service = SessionService(
        default_settings=ALL_DEFAULTS,
        memory_policy=MemoryPolicy(),
        sessions=session_repository(engine, ALL_DEFAULTS),
        retrieval=FakeRetrieval(),
        chat_models=FakeChatModelFactory(parameters={"m": configured}),
    )

    getattr(service, operation)("s-named", *arguments)

    stored = ("ollama", "m", "sys", 1, 0.9, 500, 40, 0.8, 1.1, 8192)
    assert stored_settings(engine) == [(None,) * 10, stored]
    # the file has another default at the next start: the session keeps what the person chose
    session = session_repository(engine, replace(ALL_DEFAULTS, model="newer")).get("s-named")
    assert session is not None and session.settings == ALL_DEFAULTS
    assert [message.content for message in session.conversation.get_full_history()] == ["What is RAG?"]


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO sessions (public_id, knowledge_space_id, model) VALUES ('s', 's', 'm')",
        "INSERT INTO sessions (public_id, knowledge_space_id, temperature) VALUES ('s', 's', 0.2)",
        "INSERT INTO sessions (public_id, knowledge_space_id, context_size) VALUES ('s', 's', 4096)",
    ],
)
def test_settings_are_stored_together_or_not_at_all(tmp_path: Path, statement: str) -> None:
    engine = upgraded(tmp_path)

    with pytest.raises(IntegrityError, match="ck_sessions_settings"), engine.begin() as connection:
        connection.execute(text(statement))


def test_settings_stored_before_the_other_parameters_are_kept(tmp_path: Path) -> None:
    engine = database_of_version_0_5(tmp_path)
    migrate(engine, "0003")
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE sessions SET provider = 'ollama', model = 'm', temperature = 0.2, system_message = 'Be brief', "
                "rag_enabled = 1 WHERE public_id = 's-named'"
            )
        )

    migrations.upgrade(engine)

    session = session_repository(engine).get("s-named")
    assert session is not None
    assert session.settings == SessionSettings("ollama", "m", DecodingParameters(temperature=0.2), "Be brief")

    migrate(engine, "0003", down=True)

    with engine.connect() as connection:
        kept = connection.execute(text("SELECT model, temperature FROM sessions WHERE public_id = 's-named'")).one()
        assert tuple(kept) == ("m", 0.2)
    assert "top_k" not in {column["name"] for column in inspect(engine).get_columns("sessions")}
    with pytest.raises(IntegrityError, match="ck_sessions_settings"), engine.begin() as connection:
        connection.execute(text("UPDATE sessions SET model = NULL WHERE public_id = 's-named'"))


def test_the_settings_can_be_downgraded(tmp_path: Path) -> None:
    engine = database_of_version_0_5(tmp_path)
    migrations.upgrade(engine)

    migrate(engine, "0002", down=True)

    assert "provider" not in {column["name"] for column in inspect(engine).get_columns("sessions")}
    assert [check["name"] for check in inspect(engine).get_check_constraints("sessions")] == ["ck_sessions_name_length"]
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM messages")).scalar() == 1
