# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import os
import tempfile

from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents.base import Document


class PdfSourceLoaderAdapter:
    """SourceLoaderPort for PDF files and uploaded PDF content, with pypdf."""

    def load(self, location: str, content: bytes | None = None) -> str:
        """The text of all pages; an empty string when nothing could be read."""
        pages: list[Document] = (
            self._load_upload(location, content) if content is not None else self._load_file(location)
        )
        return "".join(page.page_content for page in pages)

    def _load_upload(self, filename: str, content: bytes) -> list[Document]:
        """Uploaded bytes: pypdf reads files, so they are written to a temporary one."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = os.path.join(tmp_dir, os.path.basename(filename))
            with open(tmp_path, "wb") as f:
                f.write(content)
            return self._load_file(tmp_path)

    def _load_file(self, path: str) -> list[Document]:
        """A PDF file; no pages if it does not exist."""
        if not (os.path.isfile(path) and path.lower().endswith(".pdf")):
            return []
        return PyPDFLoader(file_path=path).load()
