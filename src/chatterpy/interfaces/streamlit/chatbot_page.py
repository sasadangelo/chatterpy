# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Callable
from typing import cast

import streamlit as st
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from streamlit.delta_generator import DeltaGenerator

from chatterpy.bootstrap import ChatServices
from chatterpy.interfaces.streamlit.page import Page


# This class is responsible for displaying the ChatBOT page using Streamlit.
class ChatBotPage(Page):
    def __init__(self, services_factory: Callable[[], ChatServices]) -> None:
        # Builds the services of a browser session the first time the page is rendered in it
        self._services_factory: Callable[[], ChatServices] = services_factory

    # Renders the ChatBOT page.
    def render(self) -> None:
        # Initialize the page with the title, header, and sidebar.
        self.__init_page()
        # Initialize the conversation.
        self.__init_messages()

        # Display chat history first
        services: ChatServices = cast(ChatServices, st.session_state.services)
        messages: list[BaseMessage] = services.sessions.get_messages()
        for message in messages:
            if isinstance(message, AIMessage):
                with st.chat_message(name="assistant"):
                    st.markdown(body=message.content)
            elif isinstance(message, HumanMessage):
                with st.chat_message(name="user"):
                    st.markdown(body=message.content)

        # Supervise user input
        if user_input := st.chat_input("Input your question!"):
            # Display user message immediately
            with st.chat_message(name="user"):
                st.markdown(body=user_input)

            # Display assistant response with streaming
            with st.chat_message(name="assistant"):
                message_placeholder: DeltaGenerator = st.empty()
                full_response = ""

                # Stream the response (the spinner is not needed with streaming)
                for chunk in services.answering.get_answer(question=user_input):
                    if chunk.content:
                        # Handle content as string
                        content = chunk.content if isinstance(chunk.content, str) else str(chunk.content)
                        full_response += content
                        # Show cursor while streaming
                        message_placeholder.markdown(body=full_response + "▌")

                # Display final response without cursor
                message_placeholder.markdown(body=full_response)

    # Initialize the ChatBOT page
    def __init_page(self) -> None:
        st.set_page_config(page_title="ChatterPy")
        st.header(body="ChatterPy")
        if "services" not in st.session_state:
            services: ChatServices = self._services_factory()
            st.session_state.services = services
        else:
            services = cast(ChatServices, st.session_state.services)
        session_service = services.sessions
        retrieval = services.knowledge.retrieval
        ingestion = services.knowledge.ingestion

        # Sidebar: Session Management
        st.sidebar.title(body="Sessions")

        # Display current session
        current_session_id: str | None = session_service.get_session_id()
        sessions: list[dict[str, str]] = session_service.list_sessions()
        current_session: dict[str, str] | None = next(
            (session for session in sessions if session["id"] == current_session_id),
            None,
        )
        if current_session is not None:
            st.sidebar.markdown(body=f"**Current:** {current_session['name']}")
            st.sidebar.caption(body=f"ID: {current_session['id'][:8]}...")

        # New session button
        if st.sidebar.button(label="➕ New Session", key="new_session"):
            session_service.create_session()
            st.rerun()

        # List all sessions
        st.sidebar.markdown(body=f"**All Sessions ({len(sessions)}):**")

        for session in sessions:
            session_id: str = session["id"]
            session_name: str = session["name"]
            col1, col2 = st.sidebar.columns(spec=[3, 1])
            with col1:
                is_current: bool = session_id == current_session_id
                prefix = "→ " if is_current else ""
                label = f"{prefix}{session_name}"
                help_text = f"Session ID: {session_id}"
                if st.button(label, key=f"switch_{session_id}", use_container_width=True, help=help_text):
                    if not is_current:
                        session_service.switch_session(session_id)
                        st.rerun()
            with col2:
                # Delete button (disabled for current session if it's the only one)
                can_delete: bool = len(sessions) > 1
                if st.button(label="🗑️", key=f"delete_{session_id}", disabled=not can_delete):
                    if session_service.delete_session(session_id):
                        st.rerun()

        # Sidebar: Knowledge Base for the current session
        st.sidebar.markdown(body="---")
        st.sidebar.markdown(body="**📚 Knowledge Base**")

        if not retrieval.is_enabled():
            st.sidebar.caption(body="RAG is disabled (set rag.enabled: true in config.yaml to upload documents).")
        else:
            st.sidebar.caption(body="Documents are added to the current session only.")

            uploaded_files = st.sidebar.file_uploader(
                label="Upload PDF(s)", type=["pdf"], accept_multiple_files=True, key="pdf_uploader"
            )
            if uploaded_files and st.sidebar.button(label="📄 Ingest PDF(s)", key="ingest_pdf"):
                with st.spinner(text="Ingesting PDF(s)..."):
                    knowledge_space_id: str = str(session_service.get_session_id())
                    results: list[tuple[bool, str]] = [
                        ingestion.ingest_pdf(knowledge_space_id, uploaded_file.name, uploaded_file.getvalue())
                        for uploaded_file in uploaded_files
                    ]
                for success, message in results:
                    (st.sidebar.success if success else st.sidebar.error)(body=message)

            wikipedia_url: str = st.sidebar.text_input(
                label="Wikipedia URL", key="wikipedia_url_input", placeholder="https://en.wikipedia.org/wiki/..."
            )
            if st.sidebar.button(label="🌐 Ingest Wikipedia Page", key="ingest_wikipedia") and wikipedia_url:
                with st.spinner(text="Ingesting Wikipedia page..."):
                    success, message = ingestion.ingest_wikipedia(str(session_service.get_session_id()), wikipedia_url)
                (st.sidebar.success if success else st.sidebar.error)(body=message)

    # Clear the conversation
    def __init_messages(self) -> None:
        clear_button: bool = st.sidebar.button(label="🗑️ Clear Conversation", key="clear")
        if clear_button:
            services: ChatServices = cast(ChatServices, st.session_state.services)
            services.sessions.clear_conversation()
            st.rerun()
