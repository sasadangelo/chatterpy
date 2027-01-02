# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The settings panel of the GUI, on the real services and a temporary database; the chat models are fakes."""

from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import streamlit as st
import yaml
from streamlit.testing.v1 import AppTest

from chatterpy.conversation.application.session_service import SessionService
from chatterpy.conversation.domain.decoding_parameters import DecodingParameters
from chatterpy.conversation.domain.session_settings import SessionSettings
from chatterpy.interfaces.streamlit.settings_panel import PARAMETER_STEPS, SettingsPanel
from chatterpy.model_gateway.adapters import langchain_chat_model_factory
from chatterpy.model_gateway.domain.model_settings import ModelSettings
from tests.unit.fakes import FakeChatModel

DEFAULT_MODEL = ("ollama", "llama3.1:latest")
OTHER_MODEL = ("ollama", "mistral:latest")


def services_of(gui: AppTest) -> Any:
    return gui.session_state.services


def selected(gui: AppTest) -> str:
    return str(gui.session_state.selected_session_id)


def stored(gui: AppTest) -> SessionSettings:
    """The settings of the selected session, as they are in the database."""
    sessions: SessionService = services_of(gui).sessions
    return sessions.get_session(selected(gui)).settings


def widget(gui: AppTest, kind: str, name: str) -> Any:
    """The widget of a setting of the selected session."""
    return getattr(gui, kind)(key=f"settings_{name}_{selected(gui)}")


def use_unlisted_model(gui: AppTest, provider: str, model: str) -> None:
    session = services_of(gui).sessions.get_session(selected(gui))
    session.choose_model(provider, model, DecodingParameters(temperature=0.5))
    services_of(gui).answering._sessions.save(session)
    gui.run()


def test_the_panel_shows_the_defaults_of_the_file(gui: AppTest) -> None:
    assert not gui.exception
    assert widget(gui, "selectbox", "model").value == DEFAULT_MODEL
    assert widget(gui, "selectbox", "model").options == ["llama3.1:latest (ollama)", "mistral:latest (ollama)"]
    shown = {name: widget(gui, "number_input", name).value for name in DecodingParameters.names()}
    assert shown == stored(gui).parameters.as_dict()
    assert widget(gui, "toggle", "rag").value is True
    assert widget(gui, "text_area", "system_message").value.startswith("You are a helpful, respectful")


def test_every_decoding_parameter_has_a_field() -> None:
    assert tuple(PARAMETER_STEPS) == DecodingParameters.names()


def test_changes_are_stored_for_the_current_session_only(gui: AppTest) -> None:
    first = selected(gui)
    defaults = stored(gui)
    gui.button(key="new_session").click().run()
    second = selected(gui)

    widget(gui, "number_input", "temperature").set_value(0.2).run()
    widget(gui, "number_input", "max_tokens").set_value(300).run()
    widget(gui, "toggle", "rag").set_value(False).run()
    widget(gui, "text_area", "system_message").set_value("Answer like Robinson Crusoe.").run()

    assert not gui.exception
    changed = stored(gui)
    assert (changed.parameters.temperature, changed.parameters.max_tokens) == (0.2, 300)
    assert (changed.rag_enabled, changed.system_message) == (False, "Answer like Robinson Crusoe.")

    gui.button(key=f"switch_{first}").click().run()
    assert stored(gui) == defaults
    assert widget(gui, "number_input", "temperature").value == 0.9
    assert widget(gui, "toggle", "rag").value is True

    gui.button(key=f"switch_{second}").click().run()
    assert widget(gui, "number_input", "temperature").value == 0.2
    assert widget(gui, "number_input", "max_tokens").value == 300
    assert widget(gui, "toggle", "rag").value is False
    assert widget(gui, "text_area", "system_message").value == "Answer like Robinson Crusoe."


def test_choosing_a_model_takes_its_parameters(gui: AppTest) -> None:
    widget(gui, "number_input", "temperature").set_value(1.5).run()

    widget(gui, "selectbox", "model").set_value(OTHER_MODEL).run()

    assert (stored(gui).provider, stored(gui).model) == OTHER_MODEL
    assert stored(gui).parameters == DecodingParameters(temperature=0.3)
    assert widget(gui, "number_input", "temperature").value == 0.3
    assert widget(gui, "number_input", "max_tokens").value is None  # left to the provider


def test_the_button_brings_back_the_parameters_of_the_file(gui: AppTest) -> None:
    defaults = stored(gui)
    widget(gui, "number_input", "top_k").set_value(5).run()

    gui.button(key=f"reset_parameters_{selected(gui)}").click().run()

    assert stored(gui) == defaults
    assert widget(gui, "number_input", "top_k").value == 40


@pytest.mark.parametrize(
    ("kind", "name", "value", "message"),
    [
        ("number_input", "temperature", 3.0, "temperature must be a number between 0 and 2, not 3.0."),
        ("number_input", "context_size", 0, "context_size must be a whole number from 1"),
        ("number_input", "top_p", None, "top_p needs a number."),
        ("text_area", "system_message", "  ", "The system message cannot be empty."),
    ],
)
def test_a_wrong_value_is_explained_and_not_kept(
    gui: AppTest, kind: str, name: str, value: object, message: str
) -> None:
    before = stored(gui)
    shown_before = widget(gui, kind, name).value

    widget(gui, kind, name).set_value(value).run()

    assert [error.value.startswith(message) for error in gui.error] == [True]
    assert stored(gui) == before
    assert widget(gui, kind, name).value == shown_before
    gui.run()
    assert not gui.error  # said once


def test_a_model_that_cannot_be_set_up_is_refused(gui: AppTest, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(_: ModelSettings) -> None:
        raise ValueError("missing API key")

    monkeypatch.setattr(langchain_chat_model_factory, "create_chat_model", refuse)

    widget(gui, "selectbox", "model").set_value(OTHER_MODEL).run()

    assert "mistral:latest (ollama) cannot be set up: missing API key." in gui.error[0].value
    assert (stored(gui).provider, stored(gui).model) == DEFAULT_MODEL
    assert widget(gui, "selectbox", "model").value == DEFAULT_MODEL


def test_the_gui_and_the_cli_see_each_other_changes(
    gui: AppTest, cli: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.Selection.session_id == selected(gui)

    widget(gui, "number_input", "temperature").set_value(0.2).run()
    capsys.readouterr()
    cli.handle_command("/settings")
    assert "temperature: 0.2\n" in capsys.readouterr().out

    cli.handle_command("/model 2")
    cli.handle_command("/top_k 7")
    cli.handle_command("/rag off")
    cli.handle_command("/system Be brief.")
    gui.run()
    assert widget(gui, "selectbox", "model").value == OTHER_MODEL
    assert widget(gui, "number_input", "temperature").value == 0.3
    assert widget(gui, "number_input", "top_k").value == 7
    assert widget(gui, "toggle", "rag").value is False
    assert widget(gui, "text_area", "system_message").value == "Be brief."


def test_a_change_applies_from_the_next_question(gui: AppTest, monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[ModelSettings] = []
    model = FakeChatModel(fragments=["Hel", "lo"])

    def create(settings: ModelSettings) -> FakeChatModel:
        created.append(settings)
        return model

    monkeypatch.setattr(langchain_chat_model_factory, "create_chat_model", create)
    widget(gui, "toggle", "rag").set_value(False).run()
    widget(gui, "selectbox", "model").set_value(OTHER_MODEL).run()
    widget(gui, "number_input", "temperature").set_value(0.1).run()
    widget(gui, "text_area", "system_message").set_value("Be brief.").run()

    gui.chat_input[0].set_value("Hi!").run()

    assert not gui.exception
    assert (created[-1].model, created[-1].parameters) == ("mistral:latest", {"temperature": 0.1})
    assert model.streamed[-1][0].content == "Be brief."
    assert [message.markdown[0].value for message in gui.chat_message] == ["Hi!", "Hello"]


def test_a_model_no_longer_listed_asks_to_choose_another(gui: AppTest) -> None:
    use_unlisted_model(gui, "ollama", "removed")

    assert "The model removed (ollama) is not among the models" in gui.warning[0].value
    assert widget(gui, "selectbox", "model").value is None
    assert gui.button(key=f"reset_parameters_{selected(gui)}").disabled

    gui.chat_input[0].set_value("Hi!").run()
    assert "in the settings of the sidebar" in gui.error[0].value
    assert services_of(gui).sessions.get_messages(selected(gui)) == []

    widget(gui, "selectbox", "model").set_value(DEFAULT_MODEL).run()
    assert not gui.warning
    assert (stored(gui).provider, stored(gui).model) == DEFAULT_MODEL


def test_a_parameter_the_provider_does_not_have_is_pointed_out(gui: AppTest) -> None:
    use_unlisted_model(gui, "openai", "gpt-4")

    assert widget(gui, "number_input", "top_k").label == "top_k (not used by openai)"
    assert widget(gui, "number_input", "top_p").label == "top_p"


def test_rag_disabled_in_the_file_cannot_be_turned_on(config_path: Path, request: pytest.FixtureRequest) -> None:
    config = yaml.safe_load(config_path.read_text())
    config["rag"]["enabled"] = False
    config_path.write_text(yaml.safe_dump(config))

    gui: AppTest = request.getfixturevalue("gui")

    assert widget(gui, "toggle", "rag").disabled
    assert widget(gui, "toggle", "rag").value is False
    assert any("disabled for every session" in caption.value for caption in gui.caption)
    assert stored(gui).rag_enabled is True  # the session's own choice stays, for when RAG is enabled again


def test_a_change_to_a_session_deleted_elsewhere_moves_to_another_one(gui: AppTest, cli: ModuleType) -> None:
    deleted = selected(gui)
    field = widget(gui, "number_input", "temperature")
    cli.session_service.delete_session(deleted)

    field.set_value(0.2).run()

    assert not gui.exception
    assert selected(gui) != deleted
    assert stored(gui).parameters.temperature == 0.9


def test_a_change_is_stored_before_another_session_is_chosen(gui: AppTest) -> None:
    """The person types the instructions and presses a button at once: both reach the same run of the page."""
    first = selected(gui)
    widget(gui, "text_area", "system_message").set_value("Be brief.")

    gui.button(key="new_session").click().run()

    assert selected(gui) != first
    assert services_of(gui).sessions.get_session(first).settings.system_message == "Be brief."
    assert stored(gui).system_message != "Be brief."


def test_a_change_an_interrupted_run_did_not_store_is_stored_by_the_next(
    gui: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as interrupted:
        interrupted.setattr(SettingsPanel, "apply_changes", lambda _: st.stop())
        field = widget(gui, "number_input", "temperature")
        field.set_value(0.2).run()
        assert stored(gui).parameters.temperature == 0.9

    field.run()  # the browser sends the same values again, so no callback would run

    assert stored(gui).parameters.temperature == 0.2
    assert widget(gui, "number_input", "temperature").value == 0.2
