# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The sidebar panel that shows and changes the settings of the selected session."""

import threading
from typing import Any

import streamlit as st

from chatterpy.conversation.application.session_service import SessionService
from chatterpy.conversation.domain.decoding_parameters import DecodingParameters
from chatterpy.conversation.domain.session_settings import SessionSettings
from chatterpy.model_gateway.ports.chat_model_factory import ModelUnavailableError

CHOOSE_ANOTHER_MODEL = "Choose another model for this session in the settings of the sidebar."
# How much + and - change each decoding parameter; a whole step makes the field accept whole numbers only
PARAMETER_STEPS: dict[str, int | float] = {
    "temperature": 0.1,
    "max_tokens": 50,
    "top_k": 1,
    "top_p": 0.05,
    "repeat_penalty": 0.1,
    "context_size": 1024,
}
# The model comes first: choosing one replaces the parameters, which may have been changed after it
_SETTINGS: tuple[str, ...] = ("model", *DecodingParameters.names(), "rag", "system_message")
# One change at a time: Streamlit can start a run of the page while the earlier one is still storing a change
_change_lock = threading.Lock()


class SettingsPanel:
    """
    The settings of one session, for one run of the page.

    Streamlit can interrupt a run at any moment to start the next one, and then the callbacks of the widgets may not
    run, or run in the wrong order. So there are none: each widget is compared with the value it was last given, and a
    change that an interrupted run did not store is still there for the next one.
    """

    def __init__(self, sessions: SessionService, session_id: str, rag_available: bool) -> None:
        """
        Args:
            sessions: Reads and changes the settings
            session_id: The selected session
            rag_available: Whether RAG is enabled in the configuration, without which no session uses its documents
        """
        self._sessions: SessionService = sessions
        self._session_id: str = session_id
        self._rag_available: bool = rag_available
        self._errors: list[str] = []

    def apply_changes(self) -> None:
        """
        Store what the person changed in the panel since it was last shown. To be called before anything else in the
        page acts on the session, such as a question or the choice of another session.
        """
        with _change_lock:
            for name in _SETTINGS:
                key, given = self._key(name), self._given_key(name)
                if key in st.session_state and given in st.session_state:
                    value: Any = st.session_state[key]
                    if value != st.session_state[given]:
                        self._change(name, value)

    def render(self) -> None:
        """Show the settings in the sidebar, with the reasons why some changes were refused."""
        settings: SessionSettings = self._sessions.get_session(self._session_id).settings
        for name in _SETTINGS:
            self._give_value(name, self._shown_value(name, settings))

        st.sidebar.markdown(body="---")
        st.sidebar.markdown(body="**⚙️ Settings**")
        st.sidebar.caption(body="Of the current session only, from the next question.")
        for error in self._errors:
            st.sidebar.error(body=error)

        self._render_model(settings)
        with st.sidebar:
            self._render_parameter("temperature", settings.provider)
        self._render_rag()
        st.sidebar.text_area(label="System message", key=self._key("system_message"), height=150)
        with st.sidebar.expander(label="More parameters"):
            st.caption(body="An empty field is left to the provider's default.")
            for name in DecodingParameters.names():
                if name != "temperature":
                    self._render_parameter(name, settings.provider)

    def _render_model(self, settings: SessionSettings) -> None:
        """The menu of the available models, and the button that brings back the parameters of the chosen one."""
        models: list[tuple[str, str]] = self._models()
        listed: bool = (settings.provider, settings.model) in models
        if not listed:
            st.sidebar.warning(
                body=f"The model {settings.model} ({settings.provider}) is not among the models of the configuration "
                "file. Choose another one."
            )
        st.sidebar.selectbox(
            label="Model",
            options=models,
            index=0 if listed else None,  # None lets the menu be empty; which model it shows depends on its key
            format_func=lambda model: f"{model[1]} ({model[0]})",
            key=self._key("model"),
            placeholder="Choose a model",
            help="The models of config.yaml. Choosing one also takes the parameters it has in that file.",
        )
        if st.sidebar.button(
            label="↺ Parameters of config.yaml",
            key=f"reset_parameters_{self._session_id}",
            disabled=not listed,
            help="Brings back the parameters that config.yaml has for this model.",
        ):
            with _change_lock:
                error: str | None = self._store("model", (settings.provider, settings.model))
            if error is None:
                st.rerun()
            st.sidebar.error(body=error)

    def _render_parameter(self, name: str, provider: str) -> None:
        """The field of a decoding parameter. The values it accepts are checked by the domain, as for the CLI."""
        ignored: bool = name in self._sessions.ignored_parameters(provider)
        step: int | float = PARAMETER_STEPS[name]
        st.number_input(
            label=f"{name} (not used by {provider})" if ignored else name,
            value=None,
            step=step,
            format="%d" if isinstance(step, int) else "%.6g",
            key=self._key(name),
            placeholder="default",
        )

    def _render_rag(self) -> None:
        """The switch of the session's documents: off, and locked, when RAG is disabled for every session."""
        st.sidebar.toggle(
            label="Use the documents (RAG)",
            key=self._key("rag"),
            disabled=not self._rag_available,
            help="When off, the documents of the session stay, but its answers do not use them.",
        )
        if not self._rag_available:
            st.sidebar.caption(body="RAG is disabled for every session (rag.enabled: false in config.yaml).")

    def _change(self, name: str, value: Any) -> None:
        """Store the new value of a setting, unless an interrupted run already did; keep the reason if it is refused."""
        settings: SessionSettings = self._sessions.get_session(self._session_id).settings
        if value != self._shown_value(name, settings):
            error: str | None = self._store(name, value)
            if error is not None:
                self._errors.append(error)

    def _store(self, name: str, value: Any) -> str | None:
        """Store a setting of the session; returns why it was refused, or None."""
        try:
            if name == "model":
                provider, model = value
                self._sessions.choose_model(self._session_id, provider, model)
            elif name == "rag":
                self._sessions.use_documents(self._session_id, enabled=value)
            elif name == "system_message":
                self._sessions.change_system_message(self._session_id, value)
            elif value is None:
                return f"{name} needs a number."
            else:
                self._sessions.change_parameter(self._session_id, name, value)
        except (ModelUnavailableError, ValueError) as e:
            return f"{str(e).rstrip('.')}."
        return None

    def _shown_value(self, name: str, settings: SessionSettings) -> Any:
        """The value the widget of a setting shows; no model when the session's one is no longer available."""
        if name == "model":
            model: tuple[str, str] = (settings.provider, settings.model)
            return model if model in self._models() else None
        if name == "rag":
            return settings.rag_enabled and self._rag_available
        if name == "system_message":
            return settings.system_message
        return settings.parameters.as_dict()[name]

    def _give_value(self, name: str, value: Any) -> None:
        """Make a widget show the stored value, after a refused change or one made in the CLI or in another tab."""
        key: str = self._key(name)
        if key not in st.session_state or st.session_state[key] != value:
            st.session_state[key] = value
        st.session_state[self._given_key(name)] = value

    def _models(self) -> list[tuple[str, str]]:
        """Provider and name of the available models."""
        return [(model.provider, model.model) for model in self._sessions.available_models()]

    def _key(self, name: str) -> str:
        """The key of the widget of a setting, one for each session."""
        return f"settings_{name}_{self._session_id}"

    def _given_key(self, name: str) -> str:
        """Where the value last given to the widget of a setting is kept."""
        return f"{self._key(name)}_given"
