# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import re
from typing import Any
from urllib.parse import ParseResult, unquote, urlparse

import wikipediaapi
from wikipediaapi import Wikipedia, WikipediaPage

from chatterpy.datasources.data_source import Source

WIKIPEDIA_URL_PATTERN = r"^(https?://)?(www\.)?(wikipedia\.org|[\w\-]+\.wikipedia\.org)/wiki/.+$"


def is_valid_wikipedia_url(url: str) -> bool:
    """
    Check whether a string is a valid Wikipedia page URL.

    Args:
        url: The URL to validate

    Returns:
        True if the URL points to a Wikipedia page, False otherwise
    """
    try:
        parsed_url: Any | ParseResult = urlparse(url)
        if not all([parsed_url.scheme, parsed_url.netloc]):
            return False
    except ValueError:
        return False

    return bool(re.match(WIKIPEDIA_URL_PATTERN, url))


class WikipediaSource(Source):
    def __init__(self, source) -> None:
        self.source = source
        self.pages: list[str] = []

    def extract_title_from_url(self) -> str:
        # Extract the page title from the Wikipedia URL
        parsed_url: ParseResult = urlparse(url=self.source)
        path: str = parsed_url.path
        if path.startswith("/wiki/"):
            return unquote(path[len("/wiki/") :])
        else:
            raise ValueError("The URL does not seem to be a valid Wikipedia URL.")

    def extract_language_from_url(self) -> str:
        # Extract the language edition from the Wikipedia URL subdomain
        # (e.g. "it.wikipedia.org" -> "it"), defaulting to "en" for
        # language-less hosts ("wikipedia.org", "www.wikipedia.org").
        parsed_url: ParseResult = urlparse(url=self.source)
        subdomain: str = parsed_url.netloc.split(".")[0].lower()
        return "en" if subdomain in ("www", "wikipedia") else subdomain

    def load_data(self) -> None:
        # Initialize the Wikipedia API using the language edition from the URL
        user_agent = "DataWaeve CLI"
        language: str = self.extract_language_from_url()
        wiki_wiki: Wikipedia = wikipediaapi.Wikipedia(user_agent=user_agent, language=language)

        # Extract the page title from the URL
        try:
            title: str = self.extract_title_from_url()
            page: WikipediaPage = wiki_wiki.page(title)

            if not page.exists():
                print(f"Page not found: {self.source}")
                return

            # Return the page content as a list of documents
            self.pages = [page.text]
            print(f"Loaded content from Wikipedia page: {self.source}")
        except Exception as e:
            print(f"An error occurred while loading Wikipedia data: {e}")

    def get_text(self) -> str:
        if self.pages:
            return self.pages[0]
        else:
            return ""
