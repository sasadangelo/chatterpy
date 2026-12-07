# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import os

from chatterpy.core import LoggerManager
from chatterpy.datasources.data_source import Source
from chatterpy.datasources.pdf_source import PDFSource
from chatterpy.datasources.wikipedia_source import WikipediaSource, is_valid_wikipedia_url
from chatterpy.datawaeve.ingestion_service import IngestionService


# DataWaeve CLI class
class DataWeaveCLI:
    def __init__(self, ingestion_service: IngestionService) -> None:
        self._logger = LoggerManager.get_logger(name=self.__class__.__name__)
        self._ingestion_service: IngestionService = ingestion_service
        self.sources: list[Source] = []

    def process_sources(self, collection_name: str | None = None) -> None:
        """
        Chunk and store all loaded sources into the given Qdrant collection.

        Args:
            collection_name: The target session's knowledge space collection.
                            If not provided, falls back to the default collection from config.
        """
        total_chunks: int = self._ingestion_service.ingest(sources=self.sources, collection_name=collection_name)
        print(f"Stored {total_chunks} chunks.")

    def load_pdf_sources(self, pdf_paths) -> None:
        for pdf_path in pdf_paths:
            if os.path.isfile(path=pdf_path) and pdf_path.endswith(".pdf"):
                self.sources.append(PDFSource(path=pdf_path))
            elif os.path.isdir(s=pdf_path):
                pdf_files = [f for f in os.listdir(pdf_path) if f.endswith(".pdf")]
                if pdf_files:
                    self.sources.append(PDFSource(path=pdf_path))
                else:
                    print(f"No PDF files found in directory: {pdf_path}")
            else:
                print(f"Invalid path or unsupported format: {pdf_path}")

    def load_wikipedia_sources(self, wikipedia_urls) -> None:
        for wikipedia_url in wikipedia_urls:
            if is_valid_wikipedia_url(url=wikipedia_url):
                self.sources.append(WikipediaSource(source=wikipedia_url))
            else:
                print(f"Invalid Wikipedia URL: {wikipedia_url}")
