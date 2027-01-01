# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from pathlib import Path

from chatterpy.core import LoggerManager
from chatterpy.interfaces.pdf_files import find_pdf_files, ingest_pdf_file
from chatterpy.knowledge.application.ingestion_service import IngestionService
from chatterpy.knowledge.domain.source import is_valid_wikipedia_url


# DataWaeve CLI class
class DataWeaveCLI:
    """Collects the documents given on the command line, then ingests each one into a session's knowledge space."""

    def __init__(self, ingestion_service: IngestionService) -> None:
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._ingestion_service: IngestionService = ingestion_service
        self.pdf_files: list[Path] = []
        self.wikipedia_urls: list[str] = []

    def process_sources(self, knowledge_space_id: str) -> int:
        """
        Ingest every collected document into a session's knowledge space, printing the outcome of each.

        Args:
            knowledge_space_id: The target session's knowledge space (its ID is the session ID)

        Returns:
            How many documents could not be added
        """
        outcomes: list[tuple[bool, str]] = [
            ingest_pdf_file(self._ingestion_service, knowledge_space_id, pdf_file) for pdf_file in self.pdf_files
        ] + [self._ingestion_service.ingest_wikipedia(knowledge_space_id, url) for url in self.wikipedia_urls]
        for success, message in outcomes:
            print(f"{'✓' if success else '✗'} {message}")
        return sum(1 for success, _ in outcomes if not success)

    def load_pdf_sources(self, pdf_paths: list[str]) -> None:
        """A PDF file, or every PDF file of a folder: each file is a document of its own."""
        for pdf_path in pdf_paths:
            try:
                self.pdf_files.extend(find_pdf_files(pdf_path))
            except ValueError as e:
                print(e)

    def load_wikipedia_sources(self, wikipedia_urls: list[str]) -> None:
        for wikipedia_url in wikipedia_urls:
            if is_valid_wikipedia_url(url=wikipedia_url):
                self.wikipedia_urls.append(wikipedia_url)
            else:
                print(f"Invalid Wikipedia URL: {wikipedia_url}")
