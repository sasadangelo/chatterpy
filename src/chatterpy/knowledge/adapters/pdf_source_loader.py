# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import os
import tempfile

from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents.base import Document

from chatterpy.knowledge.domain.source import Source


class PdfSourceLoaderAdapter:
    """SourceLoaderPort for PDF files, folders of PDF files and uploaded PDF content, with pypdf."""

    def load(self, source: Source) -> str:
        """The text of all pages; an empty string when nothing could be read."""
        if source.content is not None:
            pages: list[Document] = self._load_upload(source.location, source.content)
        else:
            pages = self._load_path(source.location)
        return "".join(page.page_content for page in pages)

    def _load_upload(self, filename: str, content: bytes) -> list[Document]:
        """Uploaded bytes: pypdf reads files, so they are written to a temporary one."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = os.path.join(tmp_dir, os.path.basename(filename))
            with open(tmp_path, "wb") as f:
                f.write(content)
            return self._load_path(tmp_path)

    def _load_path(self, path: str) -> list[Document]:
        """A PDF file, or every PDF file of a folder."""
        pages: list[Document] = []
        if os.path.isfile(path=path) and path.endswith(".pdf"):
            pages = PyPDFLoader(file_path=path).load()
            print(f"Loaded {len(pages)} pages from file: {path}")
        elif os.path.isdir(s=path):
            pdf_files: list[str] = [f for f in os.listdir(path) if f.endswith(".pdf")]
            if not pdf_files:
                print(f"No PDF files found in directory: {path}")

            for filename in pdf_files:
                docs: list[Document] = PyPDFLoader(file_path=os.path.join(path, filename)).load()
                pages.extend(docs)
                print(f"Loaded {len(docs)} pages from file: {filename}")

            print(f"Total loaded documents from directory: {len(pages)}")
        else:
            print(f"Invalid PDF source: {path}")
        return pages
