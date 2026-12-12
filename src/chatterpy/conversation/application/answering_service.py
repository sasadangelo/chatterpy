# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Iterator

from chatterpy.conversation.application.prompt import to_chat_messages
from chatterpy.conversation.application.session_service import SessionService
from chatterpy.conversation.application.summarising_service import SummarisingService
from chatterpy.conversation.domain.conversation import Conversation
from chatterpy.conversation.domain.message import Message, Role
from chatterpy.conversation.ports.retrieval import RetrievalPort
from chatterpy.core import LoggerManager
from chatterpy.model_gateway.ports.chat_model import ChatMessage, ChatModelPort

CONTEXT_PREAMBLE = "RELEVANT CONTEXT:\nUse the following information to answer the user's question:"


class AnsweringService:
    """Answers a question in the current session, with the session's history and, if enabled, retrieved context."""

    def __init__(
        self,
        chat_model: ChatModelPort,
        sessions: SessionService,
        retrieval: RetrievalPort,
        summarising: SummarisingService,
    ) -> None:
        """
        Args:
            chat_model: The chat model that writes the answers
            sessions: The sessions, to find the current one
            retrieval: The Knowledge context, to retrieve context from the session's knowledge space
            summarising: Writes the summaries of the summary memory policy
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._chat_model: ChatModelPort = chat_model
        self._sessions: SessionService = sessions
        self._retrieval: RetrievalPort = retrieval
        self._summarising: SummarisingService = summarising

    def get_answer(self, question: str) -> Iterator[str]:
        """
        Get an answer for the given question in the current session.

        This method:
        1. Retrieves relevant context from the session's knowledge space if RAG is enabled
        2. Names the session from the question if it still has the default name
        3. Adds the question to the history
        4. Builds the prompt: the history chosen by the memory policy, with the context just before the question
        5. Streams the model's answer
        6. Adds the complete answer to the history

        The retrieved context is used for this question only: it is not stored in the history.

        Args:
            question: The user's question

        Returns:
            The answer, fragment by fragment
        """
        current_session = self._sessions.get_current_session()
        if current_session is None:
            raise RuntimeError("No active session available")

        context: list[str] | None = None
        if self._retrieval.is_enabled() and current_session.knowledge_space_id:
            context = self._retrieval.retrieve(knowledge_space_id=current_session.knowledge_space_id, question=question)

        current_session.update_name_from_user_message(message=question)
        conversation: Conversation = current_session.conversation
        conversation.add_message(Message(role=Role.USER, content=question))

        messages: list[Message] = self._prompt_messages(conversation, context)
        prompt: list[ChatMessage] = to_chat_messages(conversation.system_message, messages)
        self._log_messages(prompt)

        fragments: list[str] = []
        for fragment in self._chat_model.stream(prompt):
            yield fragment
            fragments.append(fragment)

        if fragments:
            conversation.add_message(Message(role=Role.ASSISTANT, content="".join(fragments)))

    def _prompt_messages(self, conversation: Conversation, context: list[str] | None) -> list[Message]:
        """The history the memory policy chooses, ending with the question, and the context just before it."""
        to_summarise, kept = conversation.memory_policy.select(conversation.get_full_history())
        messages: list[Message] = ([self._summarising.summarise(to_summarise)] if to_summarise else []) + kept
        if context:
            context_text: str = "\n".join(context)
            content: str = f"{CONTEXT_PREAMBLE}\n\n{context_text}"
            messages.insert(len(messages) - 1, Message(role=Role.CONTEXT, content=content))
        return messages

    def _log_messages(self, messages: list[ChatMessage]) -> None:
        """Log the messages sent to the model, truncating long ones for readability."""
        self._logger.debug("=" * 80)
        self._logger.debug(f"Chat History ({len(messages)} messages sent to LLM):")
        self._logger.debug("-" * 80)
        for i, message in enumerate(messages, 1):
            content: str = message.content if len(message.content) <= 200 else message.content[:200] + "..."
            self._logger.debug(f"[{i}] {message.role.value}: {content}")
        self._logger.debug("=" * 80)
