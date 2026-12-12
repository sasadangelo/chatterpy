# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""QdrantVectorStoreAdapter against a real local Qdrant storage folder, with deterministic fake embeddings."""

from pathlib import Path

from langchain_core.embeddings import DeterministicFakeEmbedding

from chatterpy.knowledge.adapters.qdrant_vector_store import QdrantVectorStoreAdapter

SIZE = 16


def make(path: Path) -> QdrantVectorStoreAdapter:
    return QdrantVectorStoreAdapter(
        path=str(path), vector_size=SIZE, distance="Cosine", embeddings=DeterministicFakeEmbedding(size=SIZE)
    )


def test_nothing_is_opened_before_first_use(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")

    store.close()

    assert not (tmp_path / "qdrant").exists()


def test_chunks_are_stored_and_found_per_collection(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")
    try:
        store.add_chunks("ks_one", ["Rome is the capital of Italy", "Paris is the capital of France"])
        store.add_chunks("ks_two", ["Berlin is the capital of Germany"])

        # identical text has identical fake embeddings, so it comes first
        assert store.search("ks_one", "Rome is the capital of Italy", k=1) == ["Rome is the capital of Italy"]
        assert store.search("ks_two", "anything", k=5) == ["Berlin is the capital of Germany"]
    finally:
        store.close()


def test_two_adapters_on_the_same_folder_share_one_client(tmp_path: Path) -> None:
    # local Qdrant allows one client per folder: two browser tabs must not lock each other out
    first, second = make(tmp_path / "qdrant"), make(tmp_path / "qdrant")
    try:
        first.add_chunks("ks_a", ["one"])
        second.add_chunks("ks_b", ["two"])
        first.close()
        assert second.search("ks_a", "one", k=1) == ["one"]  # still open for the second adapter
    finally:
        second.close()


def test_data_survives_reopening(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")
    store.add_chunks("ks_a", ["kept"])
    store.close()

    reopened = make(tmp_path / "qdrant")
    try:
        assert reopened.search("ks_a", "kept", k=1) == ["kept"]
    finally:
        reopened.close()


def test_deleted_collection_loses_its_chunks(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")
    try:
        store.add_chunks("ks_a", ["kept"])
        store.add_chunks("ks_b", ["deleted"])

        store.delete_collection("ks_b")
        store.delete_collection("ks_never_created")  # nothing to delete: no error

        assert store.search("ks_b", "deleted", k=5) == []  # recreated empty on use
        assert store.search("ks_a", "kept", k=1) == ["kept"]
    finally:
        store.close()


def test_deleting_before_first_use_does_not_create_the_folder(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")

    store.delete_collection("ks_a")
    store.close()

    assert not (tmp_path / "qdrant").exists()


def test_deleting_with_a_closed_client_releases_the_folder_again(tmp_path: Path) -> None:
    store = make(tmp_path / "qdrant")
    store.add_chunks("ks_a", ["one"])
    store.close()

    deleter = make(tmp_path / "qdrant")
    deleter.delete_collection("ks_a")

    # the folder is free again: no client is left open on it
    assert str(tmp_path / "qdrant") not in QdrantVectorStoreAdapter._clients
    reopened = make(tmp_path / "qdrant")
    try:
        assert reopened.search("ks_a", "one", k=1) == []
    finally:
        reopened.close()
