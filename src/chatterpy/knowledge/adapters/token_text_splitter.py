# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from langchain_text_splitters import TokenTextSplitter


class TokenTextSplitterAdapter:
    """TextSplitterPort that cuts text by number of tokens, with LangChain's TokenTextSplitter."""

    def __init__(self, chunk_size: int, chunk_overlap: int) -> None:
        """
        Args:
            chunk_size: Maximum number of tokens in a chunk
            chunk_overlap: Number of tokens shared by consecutive chunks
        """
        self._splitter = TokenTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)

    def split(self, text: str) -> list[str]:
        """The chunks of the text, in order."""
        return self._splitter.split_text(text)
