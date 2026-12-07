# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Protocol


class TextSplitterPort(Protocol):
    """Splits a document's text into chunks, the unit of storage and retrieval."""

    def split(self, text: str) -> list[str]:
        """The chunks of the text, in order."""
        ...
