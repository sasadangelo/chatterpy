# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""KnowledgeSpace: defaults derived from the ID, and the embedding settings it records."""

from chatterpy.knowledge.domain.knowledge_space import KnowledgeSpace
from tests.unit.fakes import EMBEDDING

KS_ID = "123e4567-e89b-12d3-a456-426614174000"


def test_collection_name_is_derived_from_the_id() -> None:
    space = KnowledgeSpace(knowledge_space_id=KS_ID, embedding=EMBEDDING)

    assert space.vector_collection_name == "ks_123e4567_e89b_12d3_a456_426614174000"


def test_default_name_uses_the_first_8_characters_of_the_id() -> None:
    space = KnowledgeSpace(knowledge_space_id=KS_ID, embedding=EMBEDDING)

    assert space.name == "Knowledge Space 123e4567"


def test_new_space_records_its_embedding_and_a_utc_creation_time() -> None:
    space = KnowledgeSpace(knowledge_space_id=KS_ID, embedding=EMBEDDING)

    assert space.embedding == EMBEDDING
    assert space.created_at.tzinfo is not None
