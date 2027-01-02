# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ModelSettings:
    """A chat model that can be used: who runs it, where, and how it generates text unless told otherwise."""

    provider: str
    api_url: str
    model: str
    parameters: Mapping[str, object] = field(default_factory=dict)
    project_id: str | None = None  # only watsonx
