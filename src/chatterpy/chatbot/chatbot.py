# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import os
import tempfile
from collections.abc import Callable, Iterator

from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage, SystemMessage

from chatterpy.chatbot.session_manager import SessionManager
from chatterpy.core import LoggerManager
from chatterpy.datasources.pdf_source import PDFSource
from chatterpy.datasources.wikipedia_source import WikipediaSource, is_valid_wikipedia_url
from chatterpy.datawaeve.ingestion_service import IngestionService
from chatterpy.protocols import LLMProtocol
from chatterpy.rag import RAG, KnowledgeSpace


class ChatBOT:
    def __init__(
        self,
        protocol: LLMProtocol,
        session_manager: SessionManager,
        ingestion_service: IngestionService,
        rag_enabled: bool,
        rag_factory: Callable[[KnowledgeSpace], RAG],
    ) -> None:
        """
        Build the chatbot from its collaborators; see `chatterpy.bootstrap.build_chatbot`.

        Args:
            protocol: The chat model that writes the answers
            session_manager: Holds the sessions and the current one
            ingestion_service: Splits documents into chunks
            rag_enabled: Whether answers use the session's knowledge space
            rag_factory: Opens the RAG handler of a knowledge space
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._protocol: LLMProtocol = protocol
        self._session_manager: SessionManager = session_manager
        self._ingestion_service: IngestionService = ingestion_service
        self._rag_enabled: bool = rag_enabled
        self._rag_factory: Callable[[KnowledgeSpace], RAG] = rag_factory
        # Cache RAG instances per knowledge space
        self._rag_instances: dict[str, RAG] = {}

    def is_rag_enabled(self) -> bool:
        """Whether documents can be added to sessions and used in answers."""
        return self._rag_enabled

    def _get_rag_for_session(self) -> RAG | None:
        """
        Get or create a RAG instance for the current session's knowledge space.

        Returns:
            RAG instance for the current session or None if RAG is disabled
        """
        if not self._rag_enabled:
            return None

        current_session = self._session_manager.get_current_session()
        if not current_session or not current_session.knowledge_space_id:
            return None

        knowledge_space_id: str = current_session.knowledge_space_id

        # Return cached RAG instance if available
        if knowledge_space_id in self._rag_instances:
            return self._rag_instances[knowledge_space_id]

        # Create new RAG instance for this knowledge space
        knowledge_space = self._session_manager.get_knowledge_space(knowledge_space_id)
        if knowledge_space:
            rag: RAG = self._rag_factory(knowledge_space)
            self._rag_instances[knowledge_space_id] = rag
            self._logger.info(f"Created RAG instance for knowledge space: {knowledge_space_id}")
            return rag

        return None

    # Once the user insert the question, this method is called to generate the answer.
    def get_answer(self, question: str) -> Iterator[AIMessageChunk]:
        """
        Get an answer from the chatbot for the given question.

        This method:
        1. Retrieves relevant context from RAG if enabled
        2. Adds RAG context as a SystemMessage to the conversation
        3. Adds the user's question as a HumanMessage to the conversation
        4. Gets the processed messages according to the memory strategy
        5. Sends them to the LLM to get a response
        6. Adds the AI's response to the conversation history
        7. Returns the response

        Args:
            question: The user's question

        Returns:
            The AI's response as a string
        """
        # Get the current session
        current_session = self._session_manager.get_current_session()
        if current_session is None:
            raise RuntimeError("No active session available")

        # Get RAG instance for current session
        rag = self._get_rag_for_session()

        # Retrieve context from RAG if enabled
        context: list[str] | None = rag.get_context(user_message=question) if rag and rag.is_enabled() else None

        # Add RAG context as SystemMessage if available
        if context:
            context_text: str = "\n".join(context)
            context_message: str = (
                f"RELEVANT CONTEXT:\nUse the following information to answer the user's question:\n\n{context_text}"
            )
            current_session.conversation.add_message(message=SystemMessage(content=context_message))

        current_session.update_name_from_user_message(message=question)
        # Add the user's question as HumanMessage (clean, without context)
        current_session.conversation.add_message(message=HumanMessage(content=question))
        # Get the messages to send to the LLM (processed by memory strategy)
        messages_for_llm: list[BaseMessage] = current_session.conversation.get_messages_for_llm()
        # Logging the messages to send to the LLM
        self._logger.debug("=" * 80)
        self._logger.debug(f"Chat History ({len(messages_for_llm)} messages sent to LLM):")
        self._logger.debug("-" * 80)
        for i, msg in enumerate(messages_for_llm, 1):
            role: str = msg.__class__.__name__.replace("Message", "")
            content = msg.content if isinstance(msg.content, str) else str(msg.content)
            # Truncate long messages for readability
            if len(content) > 200:
                content = content[:200] + "..."
            self._logger.debug(f"[{i}] {role}: {content}")
        self._logger.debug("=" * 80)
        # Get the answer from the model
        ai_response_chunk: AIMessageChunk | None = None

        # Stream the answer from the model while accumulating the final AIMessage
        for chunk in self._protocol.stream(messages=messages_for_llm):
            yield chunk
            ai_response_chunk = chunk if ai_response_chunk is None else ai_response_chunk + chunk

        if ai_response_chunk is not None:
            ai_message: AIMessage = AIMessage(
                content=ai_response_chunk.content,
                additional_kwargs=ai_response_chunk.additional_kwargs,
                response_metadata=ai_response_chunk.response_metadata,
            )
            current_session.conversation.add_message(message=ai_message)

    def clear_conversation(self) -> None:
        """Clear the conversation history of the current session."""
        current_session = self._session_manager.get_current_session()
        if current_session is not None:
            current_session.conversation.clear_history()

    def get_message_count(self) -> int:
        """
        Get the number of messages in the current session's conversation.

        Returns:
            The count of messages in the conversation history
        """
        current_session = self._session_manager.get_current_session()
        return current_session.conversation.get_message_count() if current_session else 0

    def get_messages(self) -> list[BaseMessage]:
        """
        Get the messages in the current session's conversation.

        Returns:
            The list of messages in the conversation history
        """
        current_session = self._session_manager.get_current_session()
        return current_session.conversation.get_full_history() if current_session else []

    def get_session_id(self) -> str | None:
        """
        Get the current session ID.

        Returns:
            The unique session identifier or None if no session is active
        """
        return self._session_manager.get_current_session_id()

    def create_session(self) -> str:
        """
        Create a new session and switch to it.

        Returns:
            The ID of the newly created session
        """
        session = self._session_manager.create_session()
        self._session_manager.switch_session(session.session_id)
        self._logger.info(f"Created and switched to new session: {session.session_id}")
        return session.session_id

    def delete_session(self, session_id: str) -> bool:
        """
        Delete a session by its ID.

        Args:
            session_id: The ID of the session to delete

        Returns:
            True if the session was deleted, False otherwise
        """
        return self._session_manager.delete_session(session_id)

    def switch_session(self, session_id: str) -> bool:
        """
        Switch to a different session.

        Args:
            session_id: The ID of the session to switch to

        Returns:
            True if the switch was successful, False otherwise
        """
        return self._session_manager.switch_session(session_id)

    def list_sessions(self) -> list[dict[str, str]]:
        """
        Get a list of all sessions with ID and name.

        Returns:
            A list of session metadata dictionaries
        """
        return self._session_manager.list_sessions()

    def get_session_count(self) -> int:
        """
        Get the number of sessions.

        Returns:
            The count of sessions
        """
        return self._session_manager.get_session_count()

    def ingest_pdf(self, filename: str, content: bytes) -> tuple[bool, str]:
        """
        Ingest a PDF file into the current session's knowledge space.

        Documents are additive: multiple PDFs can be ingested into the same
        session over time, they all accumulate in that session's collection.

        Args:
            filename: The original PDF file name (used for the temp file and messages)
            content: The raw bytes of the uploaded PDF

        Returns:
            A tuple (success, message) describing the outcome
        """
        rag = self._get_rag_for_session()
        if rag is None or not rag.is_enabled() or rag.db is None:
            return False, "RAG is not enabled for this session."

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = os.path.join(tmp_dir, filename)
            with open(tmp_path, "wb") as f:
                f.write(content)
            chunks: list[str] = self._ingestion_service.chunk_source(PDFSource(path=tmp_path))

        if not chunks:
            return False, f"No content could be extracted from '{filename}'."

        rag.db.store(chunks)
        self._logger.info(f"Ingested {len(chunks)} chunks from '{filename}' into knowledge space")
        return True, f"Ingested {len(chunks)} chunks from '{filename}' into this session."

    def ingest_wikipedia(self, url: str) -> tuple[bool, str]:
        """
        Ingest a Wikipedia page into the current session's knowledge space.

        Documents are additive: multiple Wikipedia pages can be ingested into the
        same session over time, they all accumulate in that session's collection.

        Args:
            url: The URL of the Wikipedia page to ingest

        Returns:
            A tuple (success, message) describing the outcome
        """
        if not is_valid_wikipedia_url(url=url):
            return False, f"Invalid Wikipedia URL: {url}"

        rag = self._get_rag_for_session()
        if rag is None or not rag.is_enabled() or rag.db is None:
            return False, "RAG is not enabled for this session."

        chunks: list[str] = self._ingestion_service.chunk_source(WikipediaSource(source=url))
        if not chunks:
            return False, f"No content could be extracted from: {url}"

        rag.db.store(chunks)
        self._logger.info(f"Ingested {len(chunks)} chunks from '{url}' into knowledge space")
        return True, f"Ingested {len(chunks)} chunks from Wikipedia into this session."
