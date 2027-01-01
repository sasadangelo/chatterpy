# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The commands of the chat CLI that read and change the settings of the selected session, except ``/model``."""

from chatterpy.conversation.application.session_service import SessionService
from chatterpy.conversation.domain.session_settings import SessionSettings

TEMPERATURE_USAGE = "Usage: /temperature <number between 0 and 2>"
SYSTEM_USAGE = "Usage: /system <instructions for the model>"
RAG_USAGE = "Usage: /rag on|off"
CHOOSE_ANOTHER_MODEL = "Choose another model for this session with /model."


def model_label(provider: str, model: str, temperature: float | None) -> str:
    """A model and its temperature, as the CLI shows them."""
    shown: str = "the provider's default" if temperature is None else f"{temperature:g}"
    return f"{model} ({provider}), temperature {shown}"


def describe_settings(settings: SessionSettings, rag_available: bool) -> str:
    """
    The settings of a session, one per line.

    Args:
        settings: The session's settings
        rag_available: Whether RAG is enabled in the configuration, without which no session uses its documents
    """
    rag: str = "on" if settings.rag_enabled else "off"
    if not rag_available:
        rag += " for this session, but disabled for every session (rag.enabled: false in config.yaml)"
    system_message: str = settings.system_message.strip().replace("\n", "\n    ")
    return (
        f"  Model: {model_label(settings.provider, settings.model, settings.temperature)}\n"
        f"  RAG: {rag}\n"
        f"  System message:\n    {system_message}"
    )


def change_temperature(sessions: SessionService, session_id: str, argument: str) -> tuple[bool, str]:
    """Set the temperature written after ``/temperature``; returns (success, message)."""
    try:
        temperature = float(argument)
    except ValueError:
        return False, TEMPERATURE_USAGE
    try:
        sessions.change_temperature(session_id, temperature)
    except ValueError as e:
        return False, f"{e}."
    return True, f"Temperature of this session: {temperature:g}"


def change_system_message(sessions: SessionService, session_id: str, argument: str) -> tuple[bool, str]:
    """Set the system message written after ``/system``; returns (success, message)."""
    if not argument.strip():
        return False, SYSTEM_USAGE
    sessions.change_system_message(session_id, argument)
    return True, "System message of this session changed"


def change_rag(sessions: SessionService, session_id: str, argument: str, rag_available: bool) -> tuple[bool, str]:
    """Turn RAG on or off as written after ``/rag``; returns (success, message)."""
    choice: str = argument.strip().lower()
    if choice not in ("on", "off"):
        return False, RAG_USAGE
    sessions.use_documents(session_id, enabled=choice == "on")
    if choice == "off":
        return True, "RAG is off for this session: its documents stay, but the answers do not use them"
    if not rag_available:
        return True, "RAG is on for this session, but disabled for every session (set rag.enabled: true in config.yaml)"
    return True, "RAG is on for this session: the answers use its documents"
