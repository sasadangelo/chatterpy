# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The migrations create the schema of docs/db-design.md and match the tables declared in the adapters."""

from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect, text
from sqlalchemy.orm import sessionmaker

from chatterpy import migrations
from chatterpy.conversation.adapters.sqlalchemy_session_repository import SqlAlchemySessionRepositoryAdapter
from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.core.database import create_database_engine, schema_change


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


def session_repository(engine: Engine) -> SqlAlchemySessionRepositoryAdapter:
    return SqlAlchemySessionRepositoryAdapter(
        sessionmaker(bind=engine, expire_on_commit=False), system_message="sys", memory_policy=MemoryPolicy()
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
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0002"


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
