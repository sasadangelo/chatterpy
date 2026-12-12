# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from chatterpy.knowledge.adapters.sqlalchemy_models import KnowledgeSpaceDAO, SourceDAO
from chatterpy.knowledge.domain.source import Source, SourceKind, SourceStatus
from chatterpy.knowledge.ports.source_repository import DuplicateSourceError, UnknownKnowledgeSpaceError

DUPLICATE_INDEX = "uq_sources_knowledge_space_id_content_hash"


class SqlAlchemySourceRepositoryAdapter:
    """
    SourceRepositoryPort on a relational database (SQLite, later PostgreSQL), one transaction per call.

    Duplicates are refused by the database's partial unique index, so two processes cannot add the same document.
    """

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory: sessionmaker[Session] = session_factory

    def add(self, source: Source) -> None:
        try:
            with self._session_factory.begin() as db:
                space_id: int | None = db.scalar(
                    select(KnowledgeSpaceDAO.id).where(KnowledgeSpaceDAO.public_id == source.knowledge_space_id)
                )
                if space_id is None:
                    raise UnknownKnowledgeSpaceError(source.knowledge_space_id)
                db.add(
                    SourceDAO(
                        public_id=source.id,
                        knowledge_space_id=space_id,
                        kind=source.kind.value,
                        name=source.name,
                        location=source.location,
                        content_hash=source.content_hash,
                        status=source.status.value,
                        chunk_count=source.chunk_count,
                        error=source.error,
                        created_at=source.created_at,
                        updated_at=source.created_at,
                    )
                )
        except IntegrityError as e:
            # SQLite names the columns of the violated index, PostgreSQL names the index
            message = str(e.orig)
            if DUPLICATE_INDEX in message or "sources.knowledge_space_id, sources.content_hash" in message:
                raise DuplicateSourceError(source) from e
            raise

    def save(self, source: Source) -> None:
        with self._session_factory.begin() as db:
            db.execute(
                update(SourceDAO)
                .where(SourceDAO.public_id == source.id)
                .values(status=source.status.value, chunk_count=source.chunk_count, error=source.error)
            )

    def list(self, knowledge_space_id: str) -> list[Source]:
        with self._session_factory() as db:
            rows = db.scalars(
                select(SourceDAO)
                .join(KnowledgeSpaceDAO, SourceDAO.knowledge_space_id == KnowledgeSpaceDAO.id)
                .where(KnowledgeSpaceDAO.public_id == knowledge_space_id)
                .order_by(SourceDAO.created_at, SourceDAO.id)
            )
            return [_to_domain(dao, knowledge_space_id) for dao in rows]


def _to_domain(dao: SourceDAO, knowledge_space_id: str) -> Source:
    return Source(
        knowledge_space_id=knowledge_space_id,
        kind=SourceKind(dao.kind),
        name=dao.name,
        location=dao.location,
        content_hash=dao.content_hash,
        source_id=dao.public_id,
        status=SourceStatus(dao.status),
        chunk_count=dao.chunk_count,
        error=dao.error,
        created_at=dao.created_at,
    )
