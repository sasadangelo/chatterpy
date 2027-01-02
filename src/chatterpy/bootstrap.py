# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""
Composition root: the only module that reads the configuration and wires the objects together.

The entry points (CLI, Streamlit, DataWaeve) call these functions; every other class receives what it needs through
its constructor.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session, sessionmaker

from chatterpy import migrations
from chatterpy.conversation.adapters.sqlalchemy_session_repository import SqlAlchemySessionRepositoryAdapter
from chatterpy.conversation.application.answering_service import AnsweringService
from chatterpy.conversation.application.session_service import SessionService
from chatterpy.conversation.application.summarising_service import SummarisingService
from chatterpy.conversation.domain.decoding_parameters import DecodingParameters
from chatterpy.conversation.domain.memory_policy import MemoryKind, MemoryPolicy
from chatterpy.conversation.domain.session_settings import SessionSettings
from chatterpy.core import (
    AppSettings,
    LogConfig,
    LoggerManager,
    MemoryConfig,
    ProtocolConfig,
    load_settings,
    setup_logging,
)
from chatterpy.core.database import create_database_engine
from chatterpy.knowledge.adapters.pdf_source_loader import PdfSourceLoaderAdapter
from chatterpy.knowledge.adapters.qdrant_vector_store import QdrantVectorStoreAdapter
from chatterpy.knowledge.adapters.sqlalchemy_knowledge_space_repository import SqlAlchemyKnowledgeSpaceRepositoryAdapter
from chatterpy.knowledge.adapters.sqlalchemy_source_repository import SqlAlchemySourceRepositoryAdapter
from chatterpy.knowledge.adapters.token_text_splitter import TokenTextSplitterAdapter
from chatterpy.knowledge.adapters.wikipedia_source_loader import WikipediaSourceLoaderAdapter
from chatterpy.knowledge.application.ingestion_service import IngestionService
from chatterpy.knowledge.application.retrieval_service import RetrievalService
from chatterpy.knowledge.domain.knowledge_space import Embedding
from chatterpy.knowledge.domain.source import SourceKind
from chatterpy.model_gateway.adapters.factory import create_embedding_model
from chatterpy.model_gateway.adapters.langchain_chat_model_factory import LangChainChatModelFactoryAdapter
from chatterpy.model_gateway.ports.chat_model_factory import ChatModelFactoryPort, ModelSettings
from chatterpy.model_gateway.ports.embedding_model import EmbeddingModelPort

# src/chatterpy/bootstrap.py -> the project root, where config.yaml and .env live
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
CONFIG_ENV_VAR = "CHATTERPY_CONFIG"
# The tokenizer that splits documents is downloaded once and kept here, not in the temporary folder that macOS empties
TOKENIZER_CACHE_DIR: Path = Path.home() / ".chatterpy" / "tiktoken"


def config_file() -> Path:
    """The configuration file: $CHATTERPY_CONFIG if set, otherwise config.yaml in the project root."""
    configured: str | None = os.environ.get(CONFIG_ENV_VAR)
    return Path(configured).expanduser() if configured else PROJECT_ROOT / "config.yaml"


def load_app_settings() -> AppSettings:
    """Load .env from the project root into the environment, then the settings from the configuration file."""
    load_dotenv(dotenv_path=PROJECT_ROOT / ".env")
    return load_settings(config_file())


def start_logging(config: LogConfig) -> None:
    """Configure logging from one of the log sections of the settings; a relative log file is in the project root."""
    log_file: str | None = str(PROJECT_ROOT / config.file) if config.file else None
    setup_logging(
        level=config.level,
        console=config.console,
        file=log_file,
        rotation=config.rotation,
        retention=config.retention,
        compression=config.compression,
    )


def database_url(settings: AppSettings) -> str:
    """The database URL of the settings. A SQLite file has "~" expanded, is relative to the project root, and gets
    its folder created."""
    url: URL = make_url(settings.database.url)
    if url.get_backend_name() != "sqlite" or url.database in (None, "", ":memory:"):
        return url.render_as_string(hide_password=False)
    path = Path(url.database or "").expanduser()
    path = path if path.is_absolute() else PROJECT_ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return url.set(database=str(path)).render_as_string(hide_password=False)


# One engine per database in a process, shared by the interfaces it serves (a CLI, the Streamlit browser tabs)
_session_factories: dict[str, sessionmaker[Session]] = {}


def database(settings: AppSettings) -> sessionmaker[Session]:
    """The connection factory of the settings' database, upgraded to the latest schema the first time."""
    url: str = database_url(settings)
    if url not in _session_factories:
        engine = create_database_engine(url, echo=settings.database.echo)
        migrations.upgrade(engine)
        _session_factories[url] = sessionmaker(bind=engine, expire_on_commit=False)
        LoggerManager.get_logger(name="bootstrap").info(f"Database: {engine.url.render_as_string()}")
    return _session_factories[url]


@dataclass(frozen=True)
class KnowledgeServices:
    """The Knowledge context's application services."""

    retrieval: RetrievalService
    ingestion: IngestionService


@dataclass(frozen=True)
class ChatServices:
    """The application services a chat interface (CLI, Streamlit) works with."""

    sessions: SessionService
    answering: AnsweringService
    knowledge: KnowledgeServices


def build_embedding_model(settings: AppSettings) -> EmbeddingModelPort:
    """The embedding model of the RAG settings, on its own URL: the chat provider may be another one."""
    return create_embedding_model(
        provider=settings.rag.embedding_protocol,
        model=settings.rag.embedding_model,
        base_url=settings.rag.embedding_api_url,
    )


def model_settings(config: ProtocolConfig) -> ModelSettings:
    """A model of the settings in the Model Gateway's terms."""
    return ModelSettings(
        provider=config.name.value,
        api_url=config.api_url,
        model=config.model.name,
        parameters=config.model.parameters,
        project_id=config.project_id,
    )


def available_models(settings: AppSettings) -> list[ModelSettings]:
    """The models a session can use: the default one, then the others. The default one may be repeated in the list."""
    default: ModelSettings = model_settings(settings.protocol)
    others: list[ModelSettings] = [model_settings(config) for config in settings.models]
    return [default] + [m for m in others if (m.provider, m.model) != (default.provider, default.model)]


def build_chat_model_factory(settings: AppSettings) -> ChatModelFactoryPort:
    """The factory of the chat models a session can use."""
    return LangChainChatModelFactoryAdapter(models=available_models(settings))


def default_session_settings(settings: AppSettings) -> SessionSettings:
    """
    The settings a new session copies. Its RAG is on even when `rag.enabled` is false: that setting turns RAG off for
    every session, and turning it on again must not leave behind sessions with their own RAG off.

    Raises:
        ValueError: If a decoding parameter of the default model has a value it does not accept
    """
    default: ModelSettings = model_settings(settings.protocol)
    return SessionSettings(
        provider=default.provider,
        model=default.model,
        parameters=DecodingParameters.from_values(default.parameters),
        system_message=settings.system_message,
        rag_enabled=True,
    )


def memory_policy(config: MemoryConfig) -> MemoryPolicy:
    """The memory policy of the settings; a window without a size keeps 10 exchanges."""
    kind = MemoryKind(config.chat_history.value)
    if kind is MemoryKind.WINDOW and config.chat_history_window is not None:
        return MemoryPolicy(kind=kind, window_size=config.chat_history_window)
    return MemoryPolicy(kind=kind)


def build_knowledge_services(settings: AppSettings) -> KnowledgeServices:
    """Retrieval and ingestion, sharing one vector store and the database. Used by DataWaeve and by the chat."""
    db: sessionmaker[Session] = database(settings)
    vector_store = QdrantVectorStoreAdapter(
        path=settings.rag.qdrant_path,
        vector_size=settings.rag.embedding_vector_size,
        distance=settings.rag.embedding_distance_function.value,
        embeddings=build_embedding_model(settings),
    )
    retrieval = RetrievalService(
        enabled=settings.rag.enabled,
        embedding=Embedding(
            provider=settings.rag.embedding_protocol,
            model=settings.rag.embedding_model,
            vector_size=settings.rag.embedding_vector_size,
            distance_function=settings.rag.embedding_distance_function.value,
        ),
        knowledge_spaces=SqlAlchemyKnowledgeSpaceRepositoryAdapter(db),
        vector_store=vector_store,
        top_k_chunks=settings.rag.top_k_chunks,
        min_relevance_score=settings.rag.min_relevance_score,
    )
    ingestion = IngestionService(
        loaders={SourceKind.PDF: PdfSourceLoaderAdapter(), SourceKind.WIKIPEDIA: WikipediaSourceLoaderAdapter()},
        text_splitter=TokenTextSplitterAdapter(
            chunk_size=settings.rag.document_chunk_size,
            chunk_overlap=settings.rag.document_chunk_overlap,
            cache_dir=TOKENIZER_CACHE_DIR,
        ),
        knowledge_spaces=retrieval,
        sources=SqlAlchemySourceRepositoryAdapter(db),
    )
    return KnowledgeServices(retrieval=retrieval, ingestion=ingestion)


def build_chat_services(settings: AppSettings) -> ChatServices:
    """Sessions, answering and knowledge services for one chat interface (a CLI process or a browser tab)."""
    logger = LoggerManager.get_logger(name="bootstrap")
    chat_models: ChatModelFactoryPort = build_chat_model_factory(settings)
    defaults: SessionSettings = default_session_settings(settings)
    # created now, so a default model that cannot be set up is reported at start and not at the first question
    chat_models.get(defaults.provider, defaults.model, defaults.parameters.as_dict())
    logger.info(f"System Message: {settings.system_message}")

    policy: MemoryPolicy = memory_policy(settings.memory)
    window = f", window {policy.window_size} exchanges" if policy.kind is MemoryKind.WINDOW else ""
    logger.info(f"Memory policy: {policy.kind.value}{window}")

    knowledge = build_knowledge_services(settings)
    repository = SqlAlchemySessionRepositoryAdapter(database(settings), default_settings=defaults, memory_policy=policy)
    sessions = SessionService(
        default_settings=defaults,
        memory_policy=policy,
        sessions=repository,
        retrieval=knowledge.retrieval,
        chat_models=chat_models,
    )
    answering = AnsweringService(
        chat_models=chat_models,
        sessions=repository,
        retrieval=knowledge.retrieval,
        summarising=SummarisingService(),
    )
    return ChatServices(sessions=sessions, answering=answering, knowledge=knowledge)
