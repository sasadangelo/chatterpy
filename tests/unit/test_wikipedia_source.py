# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Characterisation tests: Wikipedia URL validation and parsing (Chatterpy 0.2.0)."""

import pytest

from chatterpy.knowledge.adapters.wikipedia_source_loader import language_from_url, title_from_url
from chatterpy.knowledge.domain.source import is_valid_wikipedia_url


@pytest.mark.parametrize(
    "url",
    [
        "https://en.wikipedia.org/wiki/Retrieval-augmented_generation",
        "https://it.wikipedia.org/wiki/Roma",
        "http://www.wikipedia.org/wiki/Python",
        "https://en.m.wikipedia.org/wiki/Rome",  # the mobile site
    ],
)
def test_valid_wikipedia_urls(url: str) -> None:
    assert is_valid_wikipedia_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "en.wikipedia.org/wiki/Roma",  # no scheme
        "https://example.com/wiki/Roma",
        "https://en.wikipedia.org/w/index.php?title=Roma",
        "https://en.wikipedia.org/wiki/",
        "not a url",
    ],
)
def test_invalid_wikipedia_urls(url: str) -> None:
    assert not is_valid_wikipedia_url(url)


@pytest.mark.parametrize(
    ("url", "language"),
    [
        ("https://it.wikipedia.org/wiki/Roma", "it"),
        ("https://EN.wikipedia.org/wiki/Rome", "en"),
        ("https://www.wikipedia.org/wiki/Rome", "en"),
        ("https://wikipedia.org/wiki/Rome", "en"),
        ("https://it.m.wikipedia.org/wiki/Roma", "it"),
    ],
)
def test_language_comes_from_the_subdomain(url: str, language: str) -> None:
    assert language_from_url(url) == language


def test_title_is_decoded_from_the_path() -> None:
    assert title_from_url("https://it.wikipedia.org/wiki/Citt%C3%A0_del_Vaticano") == "Città_del_Vaticano"


def test_title_of_a_non_wiki_path_is_an_error() -> None:
    with pytest.raises(ValueError):
        title_from_url("https://it.wikipedia.org/w/index.php")
