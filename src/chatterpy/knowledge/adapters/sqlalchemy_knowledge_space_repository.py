# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Any, cast

from sqlalchemy import CursorResult, delete, select
from sqlalchemy.orm import Session, sessionmaker

from chatterpy.knowledge.adapters.sqlalchemy_models import KnowledgeSpaceDAO
from chatterpy.knowledge.domain.knowledge_space import Embedding, KnowledgeSpace


class SqlAlchemyKnowledgeSpaceRepositoryAdapter:
    """KnowledgeSpaceRepositoryPort on a relational database (SQLite, later PostgreSQL), one transaction per call."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory: sessionmaker[Session] = session_factory

    def add(self, knowledge_space: KnowledgeSpace) -> None:
        embedding: Embedding = knowledge_space.embedding
        with self._session_factory.begin() as db:
            db.add(
                KnowledgeSpaceDAO(
                    public_id=knowledge_space.id,
                    name=knowledge_space.name,
                    vector_collection_name=knowledge_space.vector_collection_name,
                    embedding_provider=embedding.provider,
                    embedding_model=embedding.model,
                    vector_size=embedding.vector_size,
                    distance_function=embedding.distance_function,
                    created_at=knowledge_space.created_at,
                    updated_at=knowledge_space.created_at,
                )
            )

    def get(self, knowledge_space_id: str) -> KnowledgeSpace | None:
        with self._session_factory() as db:
            dao: KnowledgeSpaceDAO | None = db.scalar(
                select(KnowledgeSpaceDAO).where(KnowledgeSpaceDAO.public_id == knowledge_space_id)
            )
            return _to_domain(dao) if dao is not None else None

    def delete(self, knowledge_space_id: str) -> bool:
        """Its sources are deleted by the database (ON DELETE CASCADE)."""
        with self._session_factory.begin() as db:
            deleted = cast(
                CursorResult[Any],
                db.execute(delete(KnowledgeSpaceDAO).where(KnowledgeSpaceDAO.public_id == knowledge_space_id)),
            )
            return deleted.rowcount > 0


def _to_domain(dao: KnowledgeSpaceDAO) -> KnowledgeSpace:
    return KnowledgeSpace(
        knowledge_space_id=dao.public_id,
        embedding=Embedding(
            provider=dao.embedding_provider,
            model=dao.embedding_model,
            vector_size=dao.vector_size,
            distance_function=dao.distance_function,
        ),
        name=dao.name,
        vector_collection_name=dao.vector_collection_name,
        created_at=dao.created_at,
    )
