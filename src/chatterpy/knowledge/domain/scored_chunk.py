# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Knowledge domain: ScoredChunk."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ScoredChunk:
    """A chunk found by a search, with its similarity to the query: the higher the score, the closer the chunk."""

    text: str
    score: float
