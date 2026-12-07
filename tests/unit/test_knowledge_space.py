# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Characterisation tests: knowledge space defaults and serialisation (Chatterpy 0.2.0)."""

import uuid
from datetime import UTC, datetime

from chatterpy.knowledge.domain.knowledge_space import KnowledgeSpace

KS_ID = "123e4567-e89b-12d3-a456-426614174000"


def test_collection_name_is_derived_from_the_id() -> None:
    space = KnowledgeSpace(knowledge_space_id=KS_ID)

    assert space.vector_collection_name == "ks_123e4567_e89b_12d3_a456_426614174000"


def test_default_name_uses_the_first_8_characters_of_the_id() -> None:
    space = KnowledgeSpace(knowledge_space_id=KS_ID)

    assert space.name == "Knowledge Space 123e4567"


def test_new_space_gets_a_uuid_and_a_utc_creation_time() -> None:
    space = KnowledgeSpace()

    assert uuid.UUID(space.id)
    assert space.created_at.tzinfo is not None


def test_dict_round_trip_keeps_every_field() -> None:
    space = KnowledgeSpace(
        knowledge_space_id=KS_ID,
        name="Docs",
        embedding_provider="ollama",
        embedding_model="nomic-embed-text",
        created_at=datetime(2026, 12, 7, 10, 0, tzinfo=UTC),
    )

    copy = KnowledgeSpace.from_dict(space.to_dict())

    assert copy.to_dict() == space.to_dict()
