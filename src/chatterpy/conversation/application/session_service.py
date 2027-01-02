# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from chatterpy.conversation.domain.decoding_parameters import DecodingParameters
from chatterpy.conversation.domain.memory_policy import MemoryPolicy
from chatterpy.conversation.domain.message import Message
from chatterpy.conversation.domain.session import Session
from chatterpy.conversation.domain.session_settings import SessionSettings
from chatterpy.conversation.ports.retrieval import RetrievalPort
from chatterpy.conversation.ports.session_repository import SessionRepositoryPort
from chatterpy.core import LoggerManager
from chatterpy.model_gateway.ports.chat_model_factory import ChatModelFactoryPort, ModelSettings, ModelUnavailableError


class SessionNotFoundError(LookupError):
    """No session has the given ID."""

    def __init__(self, session_id: str) -> None:
        super().__init__(f"Session not found: {session_id}")
        self.session_id: str = session_id


class SessionService:
    """
    Creates, lists, renames, clears and deletes sessions, and changes their settings.

    Every operation names its session: which session a person is looking at is kept by the interface (the CLI, a
    browser tab), not here. Each session owns one knowledge space in the Knowledge context, with the same ID.
    """

    def __init__(
        self,
        default_settings: SessionSettings,
        memory_policy: MemoryPolicy,
        sessions: SessionRepositoryPort,
        retrieval: RetrievalPort,
        chat_models: ChatModelFactoryPort,
    ) -> None:
        """
        Args:
            default_settings: The settings a new session starts with
            memory_policy: Which part of each session's history the model receives
            sessions: Where the sessions are kept
            retrieval: The Knowledge context, to create and delete each session's knowledge space
            chat_models: The chat models a session can choose from
        """
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._default_settings: SessionSettings = default_settings
        self._memory_policy: MemoryPolicy = memory_policy
        self._sessions: SessionRepositoryPort = sessions
        self._retrieval: RetrievalPort = retrieval
        self._chat_models: ChatModelFactoryPort = chat_models

    def create_session(self) -> Session:
        """Create a session with the default name and settings, and its knowledge space with the same ID."""
        session = Session(settings=self._default_settings, memory_policy=self._memory_policy)
        self._retrieval.create_knowledge_space(knowledge_space_id=session.knowledge_space_id)
        self._sessions.save(session)
        self._logger.info(f"Session created: {session.id} with knowledge space {session.knowledge_space_id}")
        return session

    def get_session(self, session_id: str) -> Session:
        """
        The session with this ID.

        Raises:
            SessionNotFoundError: If there is none
        """
        session: Session | None = self._sessions.get(session_id)
        if session is None:
            raise SessionNotFoundError(session_id)
        return session

    def list_sessions(self) -> list[Session]:
        """All sessions, oldest first."""
        return self._sessions.list()

    def rename_session(self, session_id: str, name: str) -> Session:
        """
        Rename a session.

        Raises:
            SessionNotFoundError: If there is no session with this ID
            ValueError: If the name is empty
        """
        session: Session = self.get_session(session_id)
        session.rename(name)
        self._sessions.save(session)
        self._logger.info(f"Session {session.id} renamed to: {session.name}")
        return session

    def delete_session(self, session_id: str) -> None:
        """
        Delete a session and its knowledge space, with the knowledge space's documents.

        Raises:
            SessionNotFoundError: If there is no session with this ID
        """
        session: Session = self.get_session(session_id)
        self._sessions.delete(session.id)
        self._retrieval.delete_knowledge_space(knowledge_space_id=session.knowledge_space_id)
        self._logger.info(f"Session deleted: {session.id}, with its knowledge space")

    def clear_conversation(self, session_id: str) -> None:
        """
        Empty a session's history; its name and documents stay.

        Raises:
            SessionNotFoundError: If there is no session with this ID
        """
        session: Session = self.get_session(session_id)
        session.conversation.clear_history()
        self._sessions.save(session)
        self._logger.info(f"Conversation cleared: {session.id}")

    def get_messages(self, session_id: str) -> list[Message]:
        """
        A session's history, oldest first.

        Raises:
            SessionNotFoundError: If there is no session with this ID
        """
        return self.get_session(session_id).conversation.get_full_history()

    def available_models(self) -> list[ModelSettings]:
        """The chat models a session can choose from, the default one first."""
        return self._chat_models.available_models()

    def choose_model(self, session_id: str, provider: str, model: str) -> Session:
        """
        Answer a session's next questions with another model, with the parameters that model is configured with.

        Raises:
            SessionNotFoundError: If there is no session with this ID
            ModelUnavailableError: If the model cannot be used; the session keeps its own
        """
        session: Session = self.get_session(session_id)
        configured: ModelSettings = self._chat_models.find(provider, model)
        try:
            parameters: DecodingParameters = DecodingParameters.from_values(configured.parameters)
        except ValueError as e:
            raise ModelUnavailableError(f"The model {model} ({provider}) has a wrong parameter: {e}.") from e
        self._chat_models.get(provider, model, parameters.as_dict())  # a model that cannot be set up is refused now
        session.choose_model(provider, model, parameters)
        return self._save_settings(session)

    def change_parameter(self, session_id: str, name: str, value: object) -> Session:
        """
        Change one decoding parameter of a session's model, for example its temperature.

        Raises:
            SessionNotFoundError: If there is no session with this ID
            ValueError: If there is no parameter with this name, or it does not accept the value
        """
        session: Session = self.get_session(session_id)
        session.change_parameter(name, value)
        return self._save_settings(session)

    def ignored_parameters(self, provider: str) -> frozenset[str]:
        """The names of the decoding parameters that have no effect with the models of a provider."""
        return self._chat_models.ignored_parameters(provider)

    def change_system_message(self, session_id: str, system_message: str) -> Session:
        """
        Change the instructions a session's model receives.

        Raises:
            SessionNotFoundError: If there is no session with this ID
            ValueError: If the system message is empty
        """
        session: Session = self.get_session(session_id)
        session.change_system_message(system_message)
        return self._save_settings(session)

    def use_documents(self, session_id: str, enabled: bool) -> Session:
        """
        Choose whether a session's answers use its documents. With RAG disabled for every session they never do.

        Raises:
            SessionNotFoundError: If there is no session with this ID
        """
        session: Session = self.get_session(session_id)
        session.use_documents(enabled)
        return self._save_settings(session)

    def _save_settings(self, session: Session) -> Session:
        """Store the settings a person has chosen, which from now on no longer follow the defaults."""
        self._sessions.save_settings(session)
        settings: SessionSettings = session.settings
        self._logger.info(
            f"Settings of session {session.id}: {settings.model} ({settings.provider}), "
            f"{settings.parameters}, RAG {'on' if settings.rag_enabled else 'off'}"
        )
        return session
