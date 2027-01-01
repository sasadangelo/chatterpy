# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""TokenTextSplitterAdapter: the tokenizer is loaded at the first split, cached in its folder, with a clear error."""

import os
from pathlib import Path

import pytest
import requests

from chatterpy.knowledge.adapters import token_text_splitter
from chatterpy.knowledge.adapters.token_text_splitter import TIKTOKEN_CACHE_DIR, TokenTextSplitterAdapter


class OfflineSplitter:
    """Stands in for LangChain's TokenTextSplitter when the tokenizer cannot be downloaded."""

    def __init__(self, **_: int) -> None:
        raise requests.exceptions.ConnectionError("Failed to resolve 'openaipublic.blob.core.windows.net'")


@pytest.fixture
def no_cache_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    """The adapter sets TIKTOKEN_CACHE_DIR: start with it empty, as unset, and restore it after the test."""
    monkeypatch.setenv(TIKTOKEN_CACHE_DIR, "")


@pytest.mark.usefixtures("no_cache_variable")
def test_nothing_is_downloaded_before_the_first_split(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(token_text_splitter, "TokenTextSplitter", OfflineSplitter)

    TokenTextSplitterAdapter(chunk_size=10, chunk_overlap=2, cache_dir=tmp_path / "tiktoken")


@pytest.mark.usefixtures("no_cache_variable")
def test_without_internet_the_error_says_what_is_missing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(token_text_splitter, "TokenTextSplitter", OfflineSplitter)
    splitter = TokenTextSplitterAdapter(chunk_size=10, chunk_overlap=2, cache_dir=tmp_path / "tiktoken")

    with pytest.raises(ConnectionError, match="could not be downloaded: check the internet connection"):
        splitter.split("some text")
    assert (tmp_path / "tiktoken").is_dir()
    assert os.environ[TIKTOKEN_CACHE_DIR] == str(tmp_path / "tiktoken")


def test_a_cache_folder_set_by_the_user_is_kept(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv(TIKTOKEN_CACHE_DIR, str(tmp_path / "mine"))
    monkeypatch.setattr(token_text_splitter, "TokenTextSplitter", OfflineSplitter)
    splitter = TokenTextSplitterAdapter(chunk_size=10, chunk_overlap=2, cache_dir=tmp_path / "tiktoken")

    with pytest.raises(ConnectionError, match="mine"):
        splitter.split("some text")
    assert not (tmp_path / "tiktoken").exists()
