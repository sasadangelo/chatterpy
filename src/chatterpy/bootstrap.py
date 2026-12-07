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
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.embeddings import Embeddings

from chatterpy.chatbot.chatbot import ChatBOT
from chatterpy.chatbot.session_manager import SessionManager
from chatterpy.core import AppSettings, LogConfig, LoggerManager, load_settings, setup_logging
from chatterpy.datawaeve.ingestion_service import IngestionService
from chatterpy.embeddings import EmbeddingProtocolFactory
from chatterpy.memory import BaseChatMemoryStrategy, MemoryFactory
from chatterpy.protocols import LLMProtocol, LLMProtocolFactory
from chatterpy.rag import RAG, KnowledgeSpace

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


def _embeddings(settings: AppSettings) -> Embeddings:
    # Embeddings use the chat provider's URL (to be fixed in migration step 0.5)
    return EmbeddingProtocolFactory.get_embedding_protocol(
        config=settings.rag, api_url=settings.protocol.api_url
    ).embeddings


def build_ingestion_service(settings: AppSettings) -> IngestionService:
    """The ingestion service, used by DataWaeve and by the chatbot."""
    return IngestionService(config=settings.rag, embeddings=lambda: _embeddings(settings))


def build_chatbot(settings: AppSettings) -> ChatBOT:
    """The chatbot with its chat model, sessions, memory strategy and knowledge spaces."""
    logger = LoggerManager.get_logger(name="bootstrap")
    protocol: LLMProtocol = LLMProtocolFactory.get_protocol(config=settings.protocol)
    logger.info(f"System Message: {settings.system_message}")

    def memory_strategy() -> BaseChatMemoryStrategy:
        return MemoryFactory.get_memory(config=settings.memory, protocol=protocol)

    def rag_for(knowledge_space: KnowledgeSpace) -> RAG:
        return RAG(config=settings.rag, embeddings=lambda: _embeddings(settings), knowledge_space=knowledge_space)

    session_manager = SessionManager(
        system_message=settings.system_message,
        memory_strategy=memory_strategy,
        embedding_provider=settings.rag.embedding_protocol,
        embedding_model=settings.rag.embedding_model,
    )
    return ChatBOT(
        protocol=protocol,
        session_manager=session_manager,
        ingestion_service=build_ingestion_service(settings),
        rag_enabled=settings.rag.enabled,
        rag_factory=rag_for,
    )
