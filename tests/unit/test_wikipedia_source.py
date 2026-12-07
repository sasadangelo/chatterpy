# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""Characterisation tests: Wikipedia URL validation and parsing (Chatterpy 0.2.0)."""

import pytest

from chatterpy.datasources.wikipedia_source import WikipediaSource, is_valid_wikipedia_url


@pytest.mark.parametrize(
    "url",
    [
        "https://en.wikipedia.org/wiki/Retrieval-augmented_generation",
        "https://it.wikipedia.org/wiki/Roma",
        "http://www.wikipedia.org/wiki/Python",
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
    ],
)
def test_language_comes_from_the_subdomain(url: str, language: str) -> None:
    assert WikipediaSource(url).extract_language_from_url() == language


def test_title_is_decoded_from_the_path() -> None:
    source = WikipediaSource("https://it.wikipedia.org/wiki/Citt%C3%A0_del_Vaticano")

    assert source.extract_title_from_url() == "Città_del_Vaticano"


def test_title_of_a_non_wiki_path_is_an_error() -> None:
    with pytest.raises(ValueError):
        WikipediaSource("https://it.wikipedia.org/w/index.php").extract_title_from_url()
