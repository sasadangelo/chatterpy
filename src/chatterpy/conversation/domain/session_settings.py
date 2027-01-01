# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from dataclasses import dataclass


@dataclass(frozen=True)
class SessionSettings:
    """
    How the answers of one session are written: which model, with which instructions, with or without its documents.

    A new session copies the application's defaults and keeps them, so a later change of the defaults does not touch it.
    """

    provider: str
    model: str
    temperature: float | None  # None: the provider's default
    system_message: str
    rag_enabled: bool = True
