# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""QdrantVectorStoreAdapter against a real local Qdrant storage folder, with deterministic fake embeddings."""

import math
from pathlib import Path

import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding

from chatterpy.knowledge.adapters.qdrant_vector_store import QdrantVectorStoreAdapter
from chatterpy.knowledge.domain.scored_chunk import ScoredChunk

SIZE = 16


def make(path: Path) -> QdrantVectorStoreAdapter:
    return QdrantVectorStoreAdapter(
        path=str(path), vector_size=SIZE, distance="Cosine", embeddings=DeterministicFakeEmbedding(size=SIZE)
    )


def texts(chunks: list[ScoredChunk]) -> list[str]:
    return [chunk.text for chunk in chunks]


class AngleEmbeddings:
    """EmbeddingModelPort for texts that are angles in degrees: the cosine of their difference is their similarity."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        angle = math.radians(float(text)) if text.isdigit() else 0.0  # LangChain embeds a dummy text to get the size
        return [math.cos(angle), math.sin(angle)]


def test_nothing_is_opened_before_first_use(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")

    store.close()

    assert not (tmp_path / "qdrant").exists()


def test_chunks_are_stored_and_found_per_collection(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")
    try:
        store.add_chunks("ks_one", ["Rome is the capital of Italy", "Paris is the capital of France"], source_id="s1")
        store.add_chunks("ks_two", ["Berlin is the capital of Germany"], source_id="s1")

        # identical text has identical fake embeddings, so it comes first
        assert texts(store.search("ks_one", "Rome is the capital of Italy", k=1)) == ["Rome is the capital of Italy"]
        assert texts(store.search("ks_two", "anything", k=5)) == ["Berlin is the capital of Germany"]
    finally:
        store.close()


def test_closer_texts_have_higher_scores(tmp_path: Path) -> None:
    store = QdrantVectorStoreAdapter(
        path=str(tmp_path / "qdrant"), vector_size=2, distance="Cosine", embeddings=AngleEmbeddings()
    )
    try:
        store.add_chunks("ks_a", ["90", "10", "60"], source_id="s1")

        found = store.search("ks_a", "10", k=3)

        assert texts(found) == ["10", "60", "90"]
        expected = [1.0, math.cos(math.radians(50)), math.cos(math.radians(80))]
        assert [chunk.score for chunk in found] == pytest.approx(expected, abs=1e-5)
    finally:
        store.close()


@pytest.mark.parametrize("distance", ["Cosine", "Euclid", "Dot"])
def test_every_distance_function_stores_and_ranks_closer_texts_higher(tmp_path: Path, distance: str) -> None:
    store = QdrantVectorStoreAdapter(
        path=str(tmp_path / "qdrant"), vector_size=2, distance=distance, embeddings=AngleEmbeddings()
    )
    try:
        store.add_chunks("ks_a", ["90", "10", "60"], source_id="s1")

        found = store.search("ks_a", "10", k=3)

        assert texts(found) == ["10", "60", "90"]
        scores = [chunk.score for chunk in found]
        assert scores == sorted(scores, reverse=True)
        assert scores[0] == pytest.approx(1.0, abs=1e-5)  # the same text: cosine 1, dot 1, Euclid 1 / (1 + 0)
    finally:
        store.close()


def test_two_adapters_on_the_same_folder_share_one_client(tmp_path: Path) -> None:
    # local Qdrant allows one client per folder: two browser tabs must not lock each other out
    first, second = make(tmp_path / "qdrant"), make(tmp_path / "qdrant")
    try:
        first.add_chunks("ks_a", ["one"], source_id="s1")
        second.add_chunks("ks_b", ["two"], source_id="s1")
        first.close()
        assert texts(second.search("ks_a", "one", k=1)) == ["one"]  # still open for the second adapter
    finally:
        second.close()


def test_data_survives_reopening(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")
    store.add_chunks("ks_a", ["kept"], source_id="s1")
    store.close()

    reopened = make(tmp_path / "qdrant")
    try:
        assert texts(reopened.search("ks_a", "kept", k=1)) == ["kept"]
    finally:
        reopened.close()


def test_deleted_collection_loses_its_chunks(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")
    try:
        store.add_chunks("ks_a", ["kept"], source_id="s1")
        store.add_chunks("ks_b", ["deleted"], source_id="s1")

        store.delete_collection("ks_b")
        store.delete_collection("ks_never_created")  # nothing to delete: no error

        assert texts(store.search("ks_b", "deleted", k=5)) == []  # recreated empty on use
        assert texts(store.search("ks_a", "kept", k=1)) == ["kept"]
    finally:
        store.close()


def test_deleting_before_first_use_does_not_create_the_folder(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")

    store.delete_collection("ks_a")
    store.close()

    assert not (tmp_path / "qdrant").exists()


def test_deleting_with_a_closed_client_releases_the_folder_again(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")
    store.add_chunks("ks_a", ["one"], source_id="s1")
    store.close()

    deleter = make(tmp_path / "qdrant")
    deleter.delete_collection("ks_a")

    # the folder is free again: no client is left open on it
    assert str(tmp_path / "qdrant") not in QdrantVectorStoreAdapter._clients
    reopened = make(tmp_path / "qdrant")
    try:
        assert texts(reopened.search("ks_a", "one", k=1)) == []
    finally:
        reopened.close()


def test_each_chunk_records_the_id_of_its_source(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")
    try:
        store.add_chunks("ks_a", ["one", "two"], source_id="source-1")

        client = store._client
        assert client is not None
        points, _ = client.scroll("ks_a", with_payload=True)
        assert [point.payload["metadata"] for point in points if point.payload] == [{"source_id": "source-1"}] * 2
    finally:
        store.close()
