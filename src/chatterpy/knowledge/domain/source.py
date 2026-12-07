# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import re
from dataclasses import dataclass
from enum import Enum
from urllib.parse import urlparse

WIKIPEDIA_URL_PATTERN = r"^(https?://)?(www\.)?(wikipedia\.org|[\w\-]+\.wikipedia\.org)/wiki/.+$"


class SourceKind(Enum):
    """What a document comes from."""

    PDF = "pdf"  # a PDF file or a folder of PDF files
    WIKIPEDIA = "wikipedia"  # a Wikipedia page


@dataclass(frozen=True)
class Source:
    """
    Where a document comes from.

    Attributes:
        kind: PDF or Wikipedia
        location: The path of a PDF file or folder, the name of an uploaded file, or a Wikipedia page URL
        content: The bytes of an uploaded file; None when the document is read from its location
    """

    kind: SourceKind
    location: str
    content: bytes | None = None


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
