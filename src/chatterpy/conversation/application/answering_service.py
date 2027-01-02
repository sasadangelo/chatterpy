# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from collections.abc import Iterator

from chatterpy.conversation.application.prompt import to_chat_messages
from chatterpy.conversation.application.session_service import SessionNotFoundError
from chatterpy.conversation.application.summarising_service import SummarisingService
from chatterpy.conversation.domain.conversation import Conversation
from chatterpy.conversation.domain.message import Message, Role
from chatterpy.conversation.domain.session import Session
from chatterpy.conversation.domain.session_settings import SessionSettings
from chatterpy.conversation.ports.retrieval import RetrievalPort
from chatterpy.conversation.ports.session_repository import SessionRepositoryPort
from chatterpy.core import LoggerManager
from chatterpy.model_gateway.ports.chat_model import ChatMessage, ChatModelPort
from chatterpy.model_gateway.ports.chat_model_factory import ChatModelFactoryPort

# Says where the excerpts come from: without it, the model takes them for something the user wrote earlier in the
# conversation ("as you told me before")
CONTEXT_PREAMBLE = (
    "DOCUMENT EXCERPTS:\n"
    "The following excerpts were retrieved for this question from the documents the user added to this session. "
    "They are not part of the conversation. Use them to answer, and tell the user that the information comes from "
    "their documents."
)


class AnsweringService:
    """Answers a question in a session, with the session's settings, its history and, if enabled, retrieved context."""

    def __init__(
        self,
        chat_models: ChatModelFactoryPort,
        sessions: SessionRepositoryPort,
        retrieval: RetrievalPort,
        summarising: SummarisingService,
    ) -> None:
        """
        Args:
            chat_models: Gives the chat model of each session, which writes its answers and its summaries
            sessions: Where the sessions are kept: the question and the answer are saved in theirs
            retrieval: The Knowledge context, to retrieve context from the session's knowledge space
            summarising: Writes the summaries of the summary memory policy
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._chat_models: ChatModelFactoryPort = chat_models
        self._sessions: SessionRepositoryPort = sessions
        self._retrieval: RetrievalPort = retrieval
        self._summarising: SummarisingService = summarising

    def get_answer(self, session_id: str, question: str) -> Iterator[str]:
        """
        Get an answer for the given question in a session.

        This method:
        1. Retrieves relevant context from the session's knowledge space if RAG is enabled, in general and for it
        2. Names the session from the question if it still has the default name
        3. Adds the question to the history
        4. Builds the prompt: the history chosen by the memory policy, with the context just before the question
        5. Streams the answer of the session's model
        6. Adds the complete answer to the history

        The retrieved context is used for this question only: it is not stored in the history.

        Args:
            session_id: The session the question is asked in
            question: The user's question

        Returns:
            The answer, fragment by fragment

        Raises:
            SessionNotFoundError: If there is no session with this ID
            ModelUnavailableError: If the session's model cannot be used; the question is not added to the history
        """
        session: Session | None = self._sessions.get(session_id)
        if session is None:
            raise SessionNotFoundError(session_id)

        settings: SessionSettings = session.settings
        chat_model: ChatModelPort = self._chat_models.get(
            settings.provider, settings.model, settings.parameters.as_dict()
        )
        self._logger.info(f"Session {session.id} answers with {settings.model} ({settings.provider})")

        context: list[str] | None = None
        if settings.rag_enabled and self._retrieval.is_enabled():
            context = self._retrieval.retrieve(knowledge_space_id=session.knowledge_space_id, question=question)

        session.name_from_first_message(question)
        conversation: Conversation = session.conversation
        conversation.add_message(Message(role=Role.USER, content=question))

        messages: list[Message] = self._prompt_messages(chat_model, conversation, context)
        prompt: list[ChatMessage] = to_chat_messages(settings.system_message, messages)
        self._log_messages(prompt)

        fragments: list[str] = []
        for fragment in chat_model.stream(prompt):
            yield fragment
            fragments.append(fragment)

        if fragments:
            conversation.add_message(Message(role=Role.ASSISTANT, content="".join(fragments)))
        self._sessions.save(session)

    def _prompt_messages(
        self, chat_model: ChatModelPort, conversation: Conversation, context: list[str] | None
    ) -> list[Message]:
        """The history the memory policy chooses, ending with the question, and the context just before it."""
        to_summarise, kept = conversation.memory_policy.select(conversation.get_full_history())
        summary: list[Message] = [self._summarising.summarise(chat_model, to_summarise)] if to_summarise else []
        messages: list[Message] = summary + kept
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
