# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from importlib.metadata import version
from urllib.parse import ParseResult, unquote, urlparse

import wikipediaapi
from wikipediaapi import Wikipedia, WikipediaPage

from chatterpy.knowledge.domain.source import Source

# Wikimedia's User-Agent policy refuses generic agents: name the client and give a contact URL.
USER_AGENT = f"Chatterpy/{version('chatterpy')} (https://github.com/sasadangelo/chatterpy)"


def title_from_url(url: str) -> str:
    """The page title in a Wikipedia URL, decoded (``/wiki/Citt%C3%A0`` -> ``Città``)."""
    parsed_url: ParseResult = urlparse(url=url)
    path: str = parsed_url.path
    if path.startswith("/wiki/"):
        return unquote(path[len("/wiki/") :])
    raise ValueError("The URL does not seem to be a valid Wikipedia URL.")


def language_from_url(url: str) -> str:
    """
    The language edition from the Wikipedia URL subdomain ("it.wikipedia.org" -> "it"), defaulting to "en" for
    language-less hosts ("wikipedia.org", "www.wikipedia.org").
    """
    parsed_url: ParseResult = urlparse(url=url)
    subdomain: str = parsed_url.netloc.split(".")[0].lower()
    return "en" if subdomain in ("www", "wikipedia") else subdomain


class WikipediaSourceLoaderAdapter:
    """SourceLoaderPort for Wikipedia pages, with Wikipedia-API, in the language edition of the URL."""

    def load(self, source: Source) -> str:
        """The text of the page; an empty string when the page does not exist or cannot be read."""
        url: str = source.location
        wiki_wiki: Wikipedia = wikipediaapi.Wikipedia(user_agent=USER_AGENT, language=language_from_url(url))

        try:
            page: WikipediaPage = wiki_wiki.page(title_from_url(url))
            if not page.exists():
                print(f"Page not found: {url}")
                return ""
            print(f"Loaded content from Wikipedia page: {url}")
            return page.text
        except Exception as e:
            print(f"An error occurred while loading Wikipedia data: {e}")
            return ""
