# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import json
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import CursorResult, delete, func, select
from sqlalchemy.orm import Session as DbSession
from sqlalchemy.orm import sessionmaker

from chatterpy.conversation.adapters.sqlalchemy_models import MessageDAO, SessionDAO
from chatterpy.conversation.domain.decoding_parameters import DecodingParameters
from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.conversation.domain.message import Message, Role
from chatterpy.conversation.domain.session import Session
from chatterpy.conversation.domain.session_settings import SessionSettings


class SqlAlchemySessionRepositoryAdapter:
    """
    SessionRepositoryPort on a relational database (SQLite, later PostgreSQL), one transaction per call.

    Messages are only added to a history, or all removed by clearing it, so saving a session inserts the messages
    that are not stored yet; a history shorter than the stored one was cleared, and is stored again from the start.

    A session created before sessions had settings has none stored, and gets the defaults each time it is loaded. Its
    settings are stored when a person changes one of them, even to the value it already has, so until then it follows
    the defaults of the configuration.
    """

    def __init__(
        self, session_factory: sessionmaker[DbSession], default_settings: SessionSettings, memory_policy: MemoryPolicy
    ) -> None:
        """
        Args:
            session_factory: Opens a connection to the database
            default_settings: Given to the sessions that have no settings stored
            memory_policy: Given to every session loaded: it is configuration, not stored
        """
        self._session_factory: sessionmaker[DbSession] = session_factory
        self._default_settings: SessionSettings = default_settings
        self._memory_policy: MemoryPolicy = memory_policy

    def save(self, session: Session) -> None:
        with self._session_factory.begin() as db:
            dao: SessionDAO | None = db.scalar(select(SessionDAO).where(SessionDAO.public_id == session.id))
            if dao is None:
                dao = SessionDAO(
                    public_id=session.id,
                    name=session.name,
                    knowledge_space_id=session.knowledge_space_id,
                    created_at=session.created_at,
                )
                _store_settings(dao, session.settings)
                db.add(dao)
                db.flush()
            elif session.settings != self._settings_of(dao):
                _store_settings(dao, session.settings)
            dao.name = session.name
            dao.updated_at = datetime.now(UTC)

            history: list[Message] = session.conversation.get_full_history()
            stored: int = db.scalar(select(func.count()).where(MessageDAO.session_id == dao.id)) or 0
            if len(history) < stored:
                db.execute(delete(MessageDAO).where(MessageDAO.session_id == dao.id))
                stored = 0
            db.add_all(_to_dao(dao.id, message) for message in history[stored:])

    def save_settings(self, session: Session) -> None:
        with self._session_factory.begin() as db:
            dao: SessionDAO | None = db.scalar(select(SessionDAO).where(SessionDAO.public_id == session.id))
            if dao is not None:
                _store_settings(dao, session.settings)
                dao.updated_at = datetime.now(UTC)

    def get(self, session_id: str) -> Session | None:
        with self._session_factory() as db:
            dao: SessionDAO | None = db.scalar(select(SessionDAO).where(SessionDAO.public_id == session_id))
            return self._to_domain(db, dao) if dao is not None else None

    def list(self) -> list[Session]:
        with self._session_factory() as db:
            daos = db.scalars(select(SessionDAO).order_by(SessionDAO.created_at, SessionDAO.id)).all()
            return [self._to_domain(db, dao) for dao in daos]

    def delete(self, session_id: str) -> bool:
        """Its messages are deleted by the database (ON DELETE CASCADE)."""
        with self._session_factory.begin() as db:
            deleted = cast(CursorResult[Any], db.execute(delete(SessionDAO).where(SessionDAO.public_id == session_id)))
            return deleted.rowcount > 0

    def _to_domain(self, db: DbSession, dao: SessionDAO) -> Session:
        session = Session(
            settings=self._settings_of(dao),
            memory_policy=self._memory_policy,
            session_id=dao.public_id,
            name=dao.name,
            created_at=dao.created_at,
        )
        for message in db.scalars(select(MessageDAO).where(MessageDAO.session_id == dao.id).order_by(MessageDAO.id)):
            session.conversation.add_message(
                Message(
                    role=Role(message.role),
                    content=message.content,
                    metadata=json.loads(message.metadata_json),
                    created_at=message.created_at,
                )
            )
        return session

    def _settings_of(self, dao: SessionDAO) -> SessionSettings:
        """The stored settings, or the defaults if there are none."""
        if dao.provider is None or dao.model is None or dao.system_message is None or dao.rag_enabled is None:
            return self._default_settings
        return SessionSettings(
            provider=dao.provider,
            model=dao.model,
            parameters=DecodingParameters(
                temperature=dao.temperature,
                max_tokens=dao.max_tokens,
                top_k=dao.top_k,
                top_p=dao.top_p,
                repeat_penalty=dao.repeat_penalty,
                context_size=dao.context_size,
            ),
            system_message=dao.system_message,
            rag_enabled=dao.rag_enabled,
        )


def _store_settings(dao: SessionDAO, settings: SessionSettings) -> None:
    dao.provider = settings.provider
    dao.model = settings.model
    dao.system_message = settings.system_message
    dao.rag_enabled = settings.rag_enabled
    dao.temperature = settings.parameters.temperature
    dao.max_tokens = settings.parameters.max_tokens
    dao.top_k = settings.parameters.top_k
    dao.top_p = settings.parameters.top_p
    dao.repeat_penalty = settings.parameters.repeat_penalty
    dao.context_size = settings.parameters.context_size


def _to_dao(session_id: int, message: Message) -> MessageDAO:
    return MessageDAO(
        session_id=session_id,
        role=message.role.value,
        content=message.content,
        metadata_json=json.dumps(dict(message.metadata)),
        created_at=message.created_at,
        updated_at=message.created_at,
    )
