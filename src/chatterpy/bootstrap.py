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

from chatterpy.conversation.adapters.in_memory_session_repository import InMemorySessionRepositoryAdapter
from chatterpy.conversation.application.answering_service import AnsweringService
from chatterpy.conversation.application.session_service import SessionService
from chatterpy.conversation.application.summarising_service import SummarisingService
from chatterpy.conversation.domain.memory_policy import MemoryKind, MemoryPolicy
from chatterpy.core import AppSettings, LogConfig, LoggerManager, MemoryConfig, load_settings, setup_logging
from chatterpy.knowledge.adapters.pdf_source_loader import PdfSourceLoaderAdapter
from chatterpy.knowledge.adapters.qdrant_vector_store import QdrantVectorStoreAdapter
from chatterpy.knowledge.adapters.token_text_splitter import TokenTextSplitterAdapter
from chatterpy.knowledge.adapters.wikipedia_source_loader import WikipediaSourceLoaderAdapter
from chatterpy.knowledge.application.ingestion_service import IngestionService
from chatterpy.knowledge.application.retrieval_service import RetrievalService
from chatterpy.knowledge.domain.source import SourceKind
from chatterpy.model_gateway.adapters.factory import create_chat_model, create_embedding_model
from chatterpy.model_gateway.ports.chat_model import ChatModelPort
from chatterpy.model_gateway.ports.embedding_model import EmbeddingModelPort

# src/chatterpy/bootstrap.py -> the project root, where config.yaml and .env live
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
CONFIG_ENV_VAR = "CHATTERPY_CONFIG"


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


def memory_policy(config: MemoryConfig) -> MemoryPolicy:
    """The memory policy of the settings; a window without a size keeps 10 exchanges."""
    kind = MemoryKind(config.chat_history.value)
    if kind is MemoryKind.WINDOW and config.chat_history_window is not None:
        return MemoryPolicy(kind=kind, window_size=config.chat_history_window)
    return MemoryPolicy(kind=kind)


def build_knowledge_services(settings: AppSettings) -> KnowledgeServices:
    """Retrieval and ingestion, sharing one vector store. Used by DataWaeve and by the chat."""
    vector_store = QdrantVectorStoreAdapter(
        path=settings.rag.qdrant_path,
        vector_size=settings.rag.embedding_vector_size,
        distance=settings.rag.embedding_distance_function.value,
        embeddings=build_embedding_model(settings),
    )
    retrieval = RetrievalService(
        enabled=settings.rag.enabled,
        embedding_provider=settings.rag.embedding_protocol,
        embedding_model=settings.rag.embedding_model,
        vector_store=vector_store,
        top_k_chunks=settings.rag.top_k_chunks,
    )
    ingestion = IngestionService(
        loaders={SourceKind.PDF: PdfSourceLoaderAdapter(), SourceKind.WIKIPEDIA: WikipediaSourceLoaderAdapter()},
        text_splitter=TokenTextSplitterAdapter(
            chunk_size=settings.rag.document_chunk_size, chunk_overlap=settings.rag.document_chunk_overlap
        ),
        knowledge_spaces=retrieval,
    )
    return KnowledgeServices(retrieval=retrieval, ingestion=ingestion)


def build_chat_services(settings: AppSettings) -> ChatServices:
    """Sessions, answering and knowledge services for one chat interface (a CLI process or a browser tab)."""
    logger = LoggerManager.get_logger(name="bootstrap")
    chat_model: ChatModelPort = create_chat_model(config=settings.protocol)
    logger.info(f"System Message: {settings.system_message}")

    policy: MemoryPolicy = memory_policy(settings.memory)
    window = f", window {policy.window_size} exchanges" if policy.kind is MemoryKind.WINDOW else ""
    logger.info(f"Memory policy: {policy.kind.value}{window}")

    knowledge = build_knowledge_services(settings)
    # Sessions live in memory, one repository per interface (a CLI process, a browser tab), until roadmap step 1
    repository = InMemorySessionRepositoryAdapter()
    sessions = SessionService(
        system_message=settings.system_message,
        memory_policy=policy,
        sessions=repository,
        retrieval=knowledge.retrieval,
    )
    answering = AnsweringService(
        chat_model=chat_model,
        sessions=repository,
        retrieval=knowledge.retrieval,
        summarising=SummarisingService(chat_model=chat_model),
    )
    return ChatServices(sessions=sessions, answering=answering, knowledge=knowledge)
