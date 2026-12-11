# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Iterator

from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage, SystemMessage

from chatterpy.conversation.application.session_service import SessionService
from chatterpy.conversation.ports.retrieval import RetrievalPort
from chatterpy.core import LoggerManager
from chatterpy.model_gateway.ports.chat_model import ChatModelPort


class AnsweringService:
    """Answers a question in the current session, with the session's history and, if enabled, retrieved context."""

    def __init__(self, chat_model: ChatModelPort, sessions: SessionService, retrieval: RetrievalPort) -> None:
        """
        Args:
            chat_model: The chat model that writes the answers
            sessions: The sessions, to find the current one
            retrieval: The Knowledge context, to retrieve context from the session's knowledge space
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._chat_model: ChatModelPort = chat_model
        self._sessions: SessionService = sessions
        self._retrieval: RetrievalPort = retrieval

    def get_answer(self, question: str) -> Iterator[AIMessageChunk]:
        """
        Get an answer for the given question in the current session.

        This method:
        1. Retrieves relevant context from the session's knowledge space if RAG is enabled
        2. Adds the context as a SystemMessage to the conversation
        3. Names the session from the question if it still has the default name
        4. Adds the user's question as a HumanMessage to the conversation
        5. Gets the processed messages according to the memory strategy
        6. Streams the model's answer
        7. Adds the complete answer to the conversation history

        Args:
            question: The user's question

        Returns:
            The answer, fragment by fragment
        """
        current_session = self._sessions.get_current_session()
        if current_session is None:
            raise RuntimeError("No active session available")

        # Retrieve context from the session's knowledge space if enabled
        context: list[str] | None = None
        if self._retrieval.is_enabled() and current_session.knowledge_space_id:
            context = self._retrieval.retrieve(knowledge_space_id=current_session.knowledge_space_id, question=question)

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
        self._log_messages(messages_for_llm)

        # Stream the answer from the model while accumulating the final AIMessage
        ai_response_chunk: AIMessageChunk | None = None
        for chunk in self._chat_model.stream(messages=messages_for_llm):
            yield chunk
            ai_response_chunk = chunk if ai_response_chunk is None else ai_response_chunk + chunk

        if ai_response_chunk is not None:
            ai_message: AIMessage = AIMessage(
                content=ai_response_chunk.content,
                additional_kwargs=ai_response_chunk.additional_kwargs,
                response_metadata=ai_response_chunk.response_metadata,
            )
            current_session.conversation.add_message(message=ai_message)

    def _log_messages(self, messages: list[BaseMessage]) -> None:
        """Log the messages sent to the model, truncating long ones for readability."""
        self._logger.debug("=" * 80)
        self._logger.debug(f"Chat History ({len(messages)} messages sent to LLM):")
        self._logger.debug("-" * 80)
        for i, msg in enumerate(messages, 1):
            role: str = msg.__class__.__name__.replace("Message", "")
            content = msg.content if isinstance(msg.content, str) else str(msg.content)
            if len(content) > 200:
                content = content[:200] + "..."
            self._logger.debug(f"[{i}] {role}: {content}")
        self._logger.debug("=" * 80)
