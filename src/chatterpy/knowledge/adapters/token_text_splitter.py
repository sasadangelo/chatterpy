# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import os
from pathlib import Path

from langchain_text_splitters import TokenTextSplitter

# tiktoken reads this variable when it loads an encoding; without it, it caches in the temporary folder
TIKTOKEN_CACHE_DIR = "TIKTOKEN_CACHE_DIR"


class TokenTextSplitterAdapter:
    """
    TextSplitterPort that cuts text by number of tokens, with LangChain's TokenTextSplitter.

    Its tokenizer is downloaded from the internet the first time and kept in a cache folder. It is loaded at the first
    split, not at start, so the chatbot starts and answers without internet.
    """

    def __init__(self, chunk_size: int, chunk_overlap: int, cache_dir: Path) -> None:
        """
        Args:
            chunk_size: Maximum number of tokens in a chunk
            chunk_overlap: Number of tokens shared by consecutive chunks
            cache_dir: Folder that keeps the downloaded tokenizer, unless TIKTOKEN_CACHE_DIR is already set
        """
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap
        self._cache_dir = cache_dir
        self._splitter: TokenTextSplitter | None = None

    def split(self, text: str) -> list[str]:
        """The chunks of the text, in order."""
        return self._load().split_text(text)

    def _load(self) -> TokenTextSplitter:
        """The splitter, with its tokenizer: downloaded the first time, then read from the cache."""
        if self._splitter is None:
            if not os.environ.get(TIKTOKEN_CACHE_DIR):  # unset or empty
                os.environ[TIKTOKEN_CACHE_DIR] = str(self._cache_dir)
            cache_dir = Path(os.environ[TIKTOKEN_CACHE_DIR])
            cache_dir.mkdir(parents=True, exist_ok=True)
            try:
                self._splitter = TokenTextSplitter(chunk_size=self._chunk_size, chunk_overlap=self._chunk_overlap)
            except OSError as e:  # requests' errors are OSErrors
                raise ConnectionError(
                    "The tokenizer that splits documents into chunks could not be downloaded: check the internet "
                    f"connection. It is needed once, then it is kept in {cache_dir}."
                ) from e
        return self._splitter
