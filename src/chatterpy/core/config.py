# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from enum import Enum
from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict
from pydantic_settings.sources import YamlConfigSettingsSource


class ProtocolName(str, Enum):
    OLLAMA = "ollama"
    OPENAI = "openai"
    WATSONX = "watsonx"


class ModelConfig(BaseModel):
    name: str
    parameters: dict[str, object] = {}


class ProtocolConfig(BaseModel):
    name: ProtocolName
    api_url: str
    model: ModelConfig
    project_id: str | None = None  # only watsonx


class MemoryType(str, Enum):
    BUFFER = "buffer"
    WINDOW = "window"
    SUMMARY = "summary"


class MemoryConfig(BaseModel):
    """Memory configuration settings."""

    chat_history: MemoryType = MemoryType.BUFFER
    chat_history_window: int | None = None  # only if chat_history==MemoryType.WINDOW


class DistanceFunction(str, Enum):
    COSINE = "Cosine"
    EUCLID = "Euclid"
    DOT = "Dot"


class RagConfig(BaseModel):
    """RAG (Retrieval Augmented Generation) configuration."""

    enabled: bool = True  # answers use the session's documents unless disabled
    top_k_chunks: int = 10
    # Chunks with a lower similarity score are left out; None keeps them all. The right value depends on the embedding
    # model, so config.yaml sets it next to the model, and a file that leaves it out gets no threshold.
    min_relevance_score: float | None = None
    document_chunk_size: int = 100
    document_chunk_overlap: int = 0
    qdrant_path: str = "~/.qdrant"
    qdrant_collection: str = "mycollection"
    embedding_protocol: str = "ollama"
    # The embedding provider's URL, independent of the chat provider's (protocol.api_url)
    embedding_api_url: str = "http://localhost:11434"
    embedding_model: str = "embeddinggemma-2:570m"
    embedding_vector_size: int = 768  # must match the embedding model
    embedding_distance_function: DistanceFunction = DistanceFunction.COSINE


class DatabaseConfig(BaseModel):
    """Where sessions, messages, knowledge spaces and sources are kept."""

    # A SQLAlchemy URL. For SQLite, "~" is expanded and a relative path is relative to the project root.
    url: str = "sqlite:///~/.chatterpy/chatterpy.db"
    echo: bool = False  # log every SQL statement


class LogConfig(BaseSettings):
    """Logging configuration settings."""

    level: str = Field(default="INFO", description="Log level")
    console: bool = Field(default=True, description="Enable console logging")
    file: str | None = Field(default=None, description="Log file path")
    rotation: str = Field(default="10 MB", description="Log rotation size")
    retention: str = Field(default="7 days", description="Log retention period")
    compression: str = Field(default="zip", description="Log compression format")

    model_config: ClassVar[SettingsConfigDict] = SettingsConfigDict(extra="ignore")


class AppSettings(BaseSettings):
    # The default model: a new session starts with it
    protocol: ProtocolConfig
    # Other models a session can choose, each written like `protocol`
    models: list[ProtocolConfig] = []
    system_message: str
    log: LogConfig
    datawave_log: LogConfig
    memory: MemoryConfig
    rag: RagConfig
    database: DatabaseConfig = DatabaseConfig()

    model_config: ClassVar[SettingsConfigDict] = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("models")
    @classmethod
    def _each_model_once(cls, models: list[ProtocolConfig]) -> list[ProtocolConfig]:
        """A session remembers its model by provider and name, so they must tell two models apart."""
        seen: set[tuple[ProtocolName, str]] = set()
        for config in models:
            key = (config.name, config.model.name)
            if key in seen:
                raise ValueError(f"the model {config.model.name} ({config.name.value}) is listed twice")
            seen.add(key)
        return models

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Customize settings sources: the YAML file first, then environment variables."""
        return (
            YamlConfigSettingsSource(settings_cls),
            env_settings,
            init_settings,
        )


def load_settings(config_file: Path) -> AppSettings:
    """
    Load the application settings from a YAML file.

    Only the composition root (`chatterpy.bootstrap`) calls this; every other module receives the settings, or the
    section it needs, as an argument.

    Args:
        config_file: Path of the YAML configuration file

    Returns:
        The validated settings

    Raises:
        FileNotFoundError: If the file does not exist
    """
    if not config_file.is_file():
        raise FileNotFoundError(f"Configuration file not found: {config_file}")

    # pydantic-settings reads the YAML path from the class configuration, so a subclass carries the chosen file.
    settings_cls: type[AppSettings] = type(
        "AppSettingsFromFile",
        (AppSettings,),
        {"model_config": SettingsConfigDict(**{**AppSettings.model_config, "yaml_file": config_file})},
    )
    return settings_cls()  # type: ignore[call-arg]  # values come from the YAML file
