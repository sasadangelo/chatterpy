# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The chat CLI's commands on the settings of the current session; no question reaches a model."""

from types import ModuleType

import pytest

from chatterpy.conversation.domain.decoding_parameters import DecodingParameters


def answer_with(monkeypatch: pytest.MonkeyPatch, *answers: str) -> None:
    """What the person types, then Ctrl-D."""
    typed = iter(answers)

    def fake_input(_: str) -> str:
        try:
            return next(typed)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", fake_input)


def output_of(cli: ModuleType, capsys: pytest.CaptureFixture[str], command: str) -> str:
    capsys.readouterr()
    cli.handle_command(command)
    return capsys.readouterr().out


def test_settings_shows_the_defaults_of_the_file(cli: ModuleType, capsys: pytest.CaptureFixture[str]) -> None:
    shown = output_of(cli, capsys, "/settings")

    assert "Model: llama3.1:latest (ollama)\n" in shown
    assert "temperature: 0.9\n    max_tokens: 500\n    top_k: 40\n    top_p: 0.9\n" in shown
    assert "repeat_penalty: 1.1\n    context_size: 8192\n" in shown
    assert "RAG: on\n" in shown
    assert "You are a helpful, respectful and honest assistant." in shown


def test_choose_a_model_of_the_list(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    answer_with(monkeypatch, "2")

    shown = output_of(cli, capsys, "/model")

    assert "1. * llama3.1:latest (ollama)\n  2.   mistral:latest (ollama)" in shown
    assert "✓ Model of this session: mistral:latest (ollama), temperature 0.3" in shown


@pytest.mark.parametrize(("typed", "message"), [("", ""), ("3", "✗ Invalid model number"), ("x", "✗ Invalid input")])
def test_the_model_stays_when_the_choice_is_cancelled_or_wrong(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, typed: str, message: str
) -> None:
    answer_with(monkeypatch, typed)

    assert message in output_of(cli, capsys, "/model")
    assert "Model: llama3.1:latest" in output_of(cli, capsys, "/settings")


def test_choose_a_model_by_its_number_on_the_same_line(cli: ModuleType, capsys: pytest.CaptureFixture[str]) -> None:
    shown = output_of(cli, capsys, "/model 2")

    assert shown == "✓ Model of this session: mistral:latest (ollama), temperature 0.3\n"  # no list, no question
    assert "Model: mistral:latest (ollama)\n" in output_of(cli, capsys, "/settings")


@pytest.mark.parametrize(
    ("command", "message"),
    [
        ("/model 0", "✗ Invalid model number\n"),
        ("/model 3", "✗ Invalid model number\n"),
        ("/model x", "✗ Invalid input\n"),
    ],
)
def test_a_wrong_model_number_on_the_same_line_is_explained(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], command: str, message: str
) -> None:
    before = output_of(cli, capsys, "/settings")

    assert output_of(cli, capsys, command) == message
    assert output_of(cli, capsys, "/settings") == before


def test_change_the_settings_of_the_current_session_only(cli: ModuleType, capsys: pytest.CaptureFixture[str]) -> None:
    cli.handle_command("/temperature 0.2")
    cli.handle_command("/Max_Tokens 300")
    cli.handle_command("/system Answer like Robinson Crusoe.")
    cli.handle_command("/RAG OFF")

    shown = output_of(cli, capsys, "/settings")
    assert "temperature: 0.2\n    max_tokens: 300\n    top_k: 40\n" in shown
    assert "RAG: off" in shown
    assert "Answer like Robinson Crusoe." in shown

    cli.handle_command("/new")
    assert "temperature: 0.9\n    max_tokens: 500\n" in output_of(cli, capsys, "/settings")


@pytest.mark.parametrize(
    ("command", "message"),
    [
        ("/temperature", "✗ Usage: /temperature"),
        ("/temperature hot", "✗ temperature must be a number between 0 and 2, not hot."),
        ("/temperature 3", "✗ temperature must be a number between 0 and 2, not 3."),
        ("/top_k", "✗ Usage: /top_k <number>"),
        ("/top_p 1.5", "✗ top_p must be a number between 0 and 1, not 1.5."),
        ("/max_tokens 10.5", "✗ max_tokens must be a whole number"),
        ("/context_size 0", "✗ context_size must be a whole number"),
        ("/system", "✗ Usage: /system"),
        ("/rag", "✗ Usage: /rag on|off"),
        ("/rag maybe", "✗ Usage: /rag on|off"),
    ],
)
def test_a_wrong_value_is_explained(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], command: str, message: str
) -> None:
    before = output_of(cli, capsys, "/settings")

    assert message in output_of(cli, capsys, command)
    assert output_of(cli, capsys, "/settings") == before


@pytest.mark.parametrize(
    ("command", "message"),
    [
        ("/temperature 1", "✓ temperature of this session: 1\n"),
        ("/max_tokens -1", "✓ max_tokens of this session: -1\n"),
        ("/top_k 20", "✓ top_k of this session: 20\n"),
        ("/top_p 0.5", "✓ top_p of this session: 0.5\n"),
        ("/repeat_penalty 1.3", "✓ repeat_penalty of this session: 1.3\n"),
        ("/context_size 1048576", "✓ context_size of this session: 1048576\n"),
    ],
)
def test_each_parameter_has_its_command(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], command: str, message: str
) -> None:
    assert output_of(cli, capsys, command) == message
    name, value = command.removeprefix("/").split()
    assert f"    {name}: {value}\n" in output_of(cli, capsys, "/settings")


def test_a_parameter_the_provider_does_not_have_is_pointed_out(
    cli: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    session = cli.session_service.get_session(cli.Selection.session_id)
    session.choose_model("openai", "gpt-4", DecodingParameters())
    cli.services.answering._sessions.save(session)

    assert "top_k of this session: 20, but the models of openai do not use it" in output_of(cli, capsys, "/top_k 20")
    shown = output_of(cli, capsys, "/settings")
    assert "top_k: 20 (not used by openai)\n    top_p: the provider's default\n" in shown


def test_rag_disabled_in_the_file_wins_over_the_session(cli: ModuleType, capsys: pytest.CaptureFixture[str]) -> None:
    cli.services.knowledge.retrieval._enabled = False

    assert "disabled for every session" in output_of(cli, capsys, "/rag on")
    assert "disabled for every session" in output_of(cli, capsys, "/settings")


def test_a_question_to_a_model_no_longer_listed_asks_to_choose_another(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    session = cli.session_service.get_session(cli.Selection.session_id)
    session.choose_model("ollama", "removed", DecodingParameters())
    cli.services.answering._sessions.save(session)
    answer_with(monkeypatch, "Hello?", "/list")

    cli.main()

    shown = capsys.readouterr().out
    assert "✗ The model removed (ollama) is not among the models of the configuration file." in shown
    assert "/model" in shown.split("✗")[1]
    assert "Sessions (1):" in shown  # the chat goes on
    assert cli.session_service.get_messages(session.id) == []
