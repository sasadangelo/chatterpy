# -----------------------------------------------------------------------------
# Copyright (c) 2025 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Knowledge domain: Source, a document added to a knowledge space."""

import hashlib
import re
import uuid
from datetime import UTC, datetime
from enum import Enum
from urllib.parse import unquote, urlparse

WIKIPEDIA_URL_PATTERN = r"^(https?://)?(www\.)?(wikipedia\.org|[\w\-]+(\.m)?\.wikipedia\.org)/wiki/.+$"


class SourceKind(Enum):
    """What a document comes from."""

    PDF = "pdf"  # a PDF file, read from disk or uploaded
    WIKIPEDIA = "wikipedia"  # a Wikipedia page


class SourceStatus(Enum):
    """Where the ingestion of a document is."""

    PENDING = "pending"  # being ingested
    READY = "ready"  # its chunks are in the vector store
    FAILED = "failed"  # nothing was stored; it can be added again


class Source:
    """
    A document added to a knowledge space: where it comes from, and how its ingestion went.

    Its chunks are in the vector store, each with the source's ID. A knowledge space holds a document once: two
    sources with the same content hash cannot be in it, unless the earlier one failed.
    """

    def __init__(
        self,
        knowledge_space_id: str,
        kind: SourceKind,
        name: str,
        location: str,
        content_hash: str,
        source_id: str | None = None,
        status: SourceStatus = SourceStatus.PENDING,
        chunk_count: int = 0,
        error: str | None = None,
        created_at: datetime | None = None,
    ) -> None:
        """
        Args:
            knowledge_space_id: The knowledge space it is added to
            kind: PDF or Wikipedia page
            name: The file name, or the page title
            location: The path or name of the file, or the page URL
            content_hash: See `content_hash`
            source_id: A new UUID if not given
            status: Pending for a new source
            chunk_count: How many chunks are stored
            error: Why ingestion failed; only for a failed source
            created_at: Now, in UTC, if not given
        """
        if error is not None and status is not SourceStatus.FAILED:
            raise ValueError("Only a failed source has an error")
        self._id: str = source_id if source_id else str(uuid.uuid4())
        self._knowledge_space_id: str = knowledge_space_id
        self._kind: SourceKind = kind
        self._name: str = name
        self._location: str = location
        self._content_hash: str = content_hash
        self._status: SourceStatus = status
        self._chunk_count: int = chunk_count
        self._error: str | None = error
        self._created_at: datetime = created_at if created_at else datetime.now(UTC)

    @property
    def id(self) -> str:
        return self._id

    @property
    def knowledge_space_id(self) -> str:
        return self._knowledge_space_id

    @property
    def kind(self) -> SourceKind:
        return self._kind

    @property
    def name(self) -> str:
        return self._name

    @property
    def location(self) -> str:
        return self._location

    @property
    def content_hash(self) -> str:
        return self._content_hash

    @property
    def status(self) -> SourceStatus:
        return self._status

    @property
    def chunk_count(self) -> int:
        return self._chunk_count

    @property
    def error(self) -> str | None:
        return self._error

    @property
    def created_at(self) -> datetime:
        return self._created_at

    def mark_ready(self, chunk_count: int) -> None:
        """Its chunks are stored."""
        if self._status is not SourceStatus.PENDING:
            raise ValueError(f"A {self._status.value} source cannot become ready")
        self._status = SourceStatus.READY
        self._chunk_count = chunk_count

    def mark_failed(self, error: str) -> None:
        """Ingestion failed: nothing is stored, and the document can be added again."""
        if self._status is not SourceStatus.PENDING:
            raise ValueError(f"A {self._status.value} source cannot fail")
        self._status = SourceStatus.FAILED
        self._chunk_count = 0
        self._error = error

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Source) and other._id == self._id

    def __hash__(self) -> int:
        return hash(self._id)

    def __repr__(self) -> str:
        return f"Source(id={self._id}, kind={self._kind.value}, name={self._name}, status={self._status.value})"


def content_hash(kind: SourceKind, location: str, content: bytes | None = None) -> str:
    """
    What makes two documents the same, as a SHA-256 in hex: the bytes of a PDF, whatever its name, or the normalised
    URL of a Wikipedia page.

    Raises:
        ValueError: For a PDF without content
    """
    if kind is SourceKind.PDF:
        if content is None:
            raise ValueError("A PDF is identified by its content")
        return hashlib.sha256(content).hexdigest()
    return hashlib.sha256(normalise_wikipedia_url(location).encode()).hexdigest()


def normalise_wikipedia_url(url: str) -> str:
    """
    One spelling for the URLs of the same page: https, lowercase host without "www." or the mobile "m.", decoded title
    with underscores, no query or fragment (``en.m.wikipedia.org/wiki/Robinson%20Crusoe#Plot`` ->
    ``https://en.wikipedia.org/wiki/Robinson_Crusoe``).
    """
    parsed = urlparse(url if "://" in url else f"https://{url}")
    labels: list[str] = [label for label in parsed.netloc.lower().split(".") if label not in ("www", "m")]
    title: str = unquote(parsed.path.removeprefix("/wiki/")).replace(" ", "_").rstrip("/")
    return f"https://{'.'.join(labels)}/wiki/{title}"


def wikipedia_title(url: str) -> str:
    """The page title of a Wikipedia URL, as it is read (``/wiki/Robinson_Crusoe`` -> ``Robinson Crusoe``)."""
    return normalise_wikipedia_url(url).rsplit("/wiki/", 1)[1].replace("_", " ")


def is_valid_wikipedia_url(url: str) -> bool:
    """
    Check whether a string is a valid Wikipedia page URL.

    Args:
        url: The URL to validate

    Returns:
        True if the URL points to a Wikipedia page, False otherwise
    """
    try:
        parsed_url = urlparse(url)
        if not all([parsed_url.scheme, parsed_url.netloc]):
            return False
    except ValueError:
        return False

    return bool(re.match(WIKIPEDIA_URL_PATTERN, url))
