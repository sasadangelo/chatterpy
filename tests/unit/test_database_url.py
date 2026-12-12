# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The database URL of the settings: where the SQLite file goes."""

from pathlib import Path

from chatterpy import bootstrap
from chatterpy.core import AppSettings, DatabaseConfig, LogConfig, MemoryConfig, RagConfig


def settings(url: str) -> AppSettings:
    return AppSettings.model_construct(
        system_message="",
        log=LogConfig(),
        datawave_log=LogConfig(),
        memory=MemoryConfig(),
        rag=RagConfig(),
        database=DatabaseConfig(url=url),
    )


def test_the_default_database_is_a_sqlite_file_in_the_home_folder() -> None:
    assert DatabaseConfig().url == "sqlite:///~/.chatterpy/chatterpy.db"


def test_home_is_expanded_and_the_folder_created(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))

    url = bootstrap.database_url(settings("sqlite:///~/.chatterpy/chatterpy.db"))

    assert url == f"sqlite:///{tmp_path}/.chatterpy/chatterpy.db"
    assert (tmp_path / ".chatterpy").is_dir()


def test_a_relative_sqlite_path_is_in_the_project_root(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(bootstrap, "PROJECT_ROOT", tmp_path)

    assert bootstrap.database_url(settings("sqlite:///data/chatterpy.db")) == f"sqlite:///{tmp_path}/data/chatterpy.db"


def test_other_databases_are_left_as_they_are() -> None:
    url = "postgresql+psycopg://localhost:5432/chatterpy"

    assert bootstrap.database_url(settings(url)) == url
    assert bootstrap.database_url(settings("sqlite:///:memory:")) == "sqlite:///:memory:"
