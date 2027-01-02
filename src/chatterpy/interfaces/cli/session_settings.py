# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The commands of the chat CLI that read and change the settings of the selected session, except ``/model``."""

from chatterpy.conversation.application.session_service import SessionService
from chatterpy.conversation.domain.decoding_parameters import DecodingParameters
from chatterpy.conversation.domain.session_settings import SessionSettings

# One command for each decoding parameter, with its name: /temperature, /max_tokens, ...
PARAMETER_COMMANDS: tuple[str, ...] = tuple(f"/{name}" for name in DecodingParameters.names())
SYSTEM_USAGE = "Usage: /system <instructions for the model>"
RAG_USAGE = "Usage: /rag on|off"
CHOOSE_ANOTHER_MODEL = "Choose another model for this session with /model."


def model_label(settings: SessionSettings) -> str:
    """The model of a session and the parameters that have a value, on one line."""
    parameters: list[str] = [
        f"{name} {_shown(value)}" for name, value in settings.parameters.as_dict().items() if value is not None
    ]
    return ", ".join([f"{settings.model} ({settings.provider})", *parameters])


def describe_settings(settings: SessionSettings, rag_available: bool, ignored_parameters: frozenset[str]) -> str:
    """
    The settings of a session, one per line.

    Args:
        settings: The session's settings
        rag_available: Whether RAG is enabled in the configuration, without which no session uses its documents
        ignored_parameters: The decoding parameters that have no effect with the session's provider
    """
    parameters: str = ""
    for name, value in settings.parameters.as_dict().items():
        note: str = f" (not used by {settings.provider})" if name in ignored_parameters else ""
        parameters += f"    {name}: {_shown(value)}{note}\n"
    rag: str = "on" if settings.rag_enabled else "off"
    if not rag_available:
        rag += " for this session, but disabled for every session (rag.enabled: false in config.yaml)"
    system_message: str = settings.system_message.strip().replace("\n", "\n    ")
    return (
        f"  Model: {settings.model} ({settings.provider})\n"
        f"  Parameters:\n{parameters}"
        f"  RAG: {rag}\n"
        f"  System message:\n    {system_message}"
    )


def change_parameter(sessions: SessionService, session_id: str, name: str, argument: str) -> tuple[bool, str]:
    """Set the decoding parameter with the value written after its command; returns (success, message)."""
    value: str = argument.strip()
    if not value:
        return False, f"Usage: /{name} <number>"
    try:
        settings: SessionSettings = sessions.change_parameter(session_id, name, value).settings
    except ValueError as e:
        return False, f"{e}."
    message: str = f"{name} of this session: {_shown(settings.parameters.as_dict()[name])}"
    if name in sessions.ignored_parameters(settings.provider):
        message += f", but the models of {settings.provider} do not use it"
    return True, message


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


def _shown(value: float | None) -> str:
    """The value of a parameter, as the CLI shows it."""
    if value is None:
        return "the provider's default"
    return f"{value:g}" if isinstance(value, float) else str(value)
