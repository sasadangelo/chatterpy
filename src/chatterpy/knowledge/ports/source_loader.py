# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from typing import Protocol

from chatterpy.knowledge.domain.source import Source


class SourceLoaderPort(Protocol):
    """Reads the text of a document from its source."""

    def load(self, source: Source) -> str:
        """The text of the source; an empty string when nothing could be read."""
        ...
