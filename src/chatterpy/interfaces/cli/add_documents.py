# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""The ``/add`` command of the chat CLI: documents added to the selected session."""

from collections.abc import Iterator

from chatterpy.bootstrap import KnowledgeServices
from chatterpy.interfaces.pdf_files import find_pdf_files, ingest_pdf_file

USAGE = "Usage: /add <PDF file, folder or Wikipedia URL>"


def add_documents(knowledge: KnowledgeServices, knowledge_space_id: str, location: str) -> Iterator[tuple[bool, str]]:
    """
    Add a PDF file, every PDF file of a folder or a Wikipedia page to a session's knowledge space.

    Args:
        knowledge: The Knowledge context's services
        knowledge_space_id: The session's knowledge space
        location: The path of a PDF file or of a folder, with or without quotes, or the URL of a Wikipedia page

    Yields:
        A tuple (success, message) for each document, as soon as it is done, or only one for what prevents adding any
    """
    location = _without_quotes(location.strip())
    if not location:
        yield False, USAGE
    elif not knowledge.retrieval.is_enabled():
        yield False, "RAG is disabled (set rag.enabled: true in config.yaml to add documents)."
    elif "://" in location:
        yield knowledge.ingestion.ingest_wikipedia(knowledge_space_id, location)
    else:
        try:
            pdf_files = find_pdf_files(location)
        except ValueError as e:
            yield False, str(e)
            return
        for pdf_file in pdf_files:
            yield ingest_pdf_file(knowledge.ingestion, knowledge_space_id, pdf_file)


def _without_quotes(text: str) -> str:
    """A path copied from a shell may be in quotes."""
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    return text
