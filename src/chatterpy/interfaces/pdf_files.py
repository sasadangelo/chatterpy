# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""PDF files given by their path: shared by the command lines (the chat CLI and DataWaeve)."""

from pathlib import Path

from chatterpy.knowledge.application.ingestion_service import IngestionService


def find_pdf_files(location: str) -> list[Path]:
    """
    The PDF files at a path: the file itself, or every PDF file of a folder (not of its subfolders), by name.

    Args:
        location: The path of a PDF file or of a folder; "~" is the home folder

    Raises:
        ValueError: If there are none, with a message for the user
    """
    try:
        path: Path = Path(location).expanduser()
        if path.is_dir():
            pdf_files: list[Path] = sorted(file for file in path.iterdir() if _is_pdf_file(file))
            if not pdf_files:
                raise ValueError(f"No PDF files found in directory: {location}")
            return pdf_files
        if _is_pdf_file(path):
            return [path]
    except (OSError, RuntimeError) as e:  # not accessible, or "~" of an unknown user
        raise ValueError(f"Path cannot be read: {location} ({e})") from e
    raise ValueError(f"Invalid path or unsupported format: {location}")


def ingest_pdf_file(ingestion: IngestionService, knowledge_space_id: str, pdf_file: Path) -> tuple[bool, str]:
    """
    Ingest a PDF file of the disk into a session's knowledge space.

    Returns:
        A tuple (success, message) describing the outcome
    """
    try:
        content: bytes = pdf_file.read_bytes()
    except OSError as e:
        return False, f"'{pdf_file.name}' could not be read: {e.strerror}"
    return ingestion.ingest_pdf(knowledge_space_id, filename=pdf_file.name, content=content, location=str(pdf_file))


def _is_pdf_file(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() == ".pdf"
