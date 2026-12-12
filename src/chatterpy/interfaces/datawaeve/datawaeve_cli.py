# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import os
from pathlib import Path

from chatterpy.core import LoggerManager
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
            self._ingestion_service.ingest_pdf(
                knowledge_space_id, filename=pdf_file.name, content=pdf_file.read_bytes(), location=str(pdf_file)
            )
            for pdf_file in self.pdf_files
        ] + [self._ingestion_service.ingest_wikipedia(knowledge_space_id, url) for url in self.wikipedia_urls]
        for success, message in outcomes:
            print(f"{'✓' if success else '✗'} {message}")
        return sum(1 for success, _ in outcomes if not success)

    def load_pdf_sources(self, pdf_paths: list[str]) -> None:
        """A PDF file, or every PDF file of a folder: each file is a document of its own."""
        for pdf_path in pdf_paths:
            path = Path(os.path.expanduser(pdf_path))
            if path.is_file() and path.suffix.lower() == ".pdf":
                self.pdf_files.append(path)
            elif path.is_dir():
                pdf_files: list[Path] = sorted(f for f in path.iterdir() if f.is_file() and f.suffix.lower() == ".pdf")
                if pdf_files:
                    self.pdf_files.extend(pdf_files)
                else:
                    print(f"No PDF files found in directory: {pdf_path}")
            else:
                print(f"Invalid path or unsupported format: {pdf_path}")

    def load_wikipedia_sources(self, wikipedia_urls: list[str]) -> None:
        for wikipedia_url in wikipedia_urls:
            if is_valid_wikipedia_url(url=wikipedia_url):
                self.wikipedia_urls.append(wikipedia_url)
            else:
                print(f"Invalid Wikipedia URL: {wikipedia_url}")
