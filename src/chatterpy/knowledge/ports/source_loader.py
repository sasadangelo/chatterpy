# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Protocol


class SourceLoaderPort(Protocol):
    """Reads the text of a document from its source."""

    def load(self, location: str, content: bytes | None = None) -> str:
        """
        The text of a document; an empty string when nothing could be read.

        Args:
            location: The path or name of a file, or a page URL
            content: The bytes of the document, when it is not read from its location
        """
        ...
