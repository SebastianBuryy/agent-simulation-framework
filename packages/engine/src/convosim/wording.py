"""Compares texts by the words that carry their meaning."""

import re

_WORD = re.compile(r"\w+")
_SHORTEST_WORD = 4


def telling_words(text: str) -> set[str]:
    """The figures and longer words of `text`."""
    return {word for word in _WORD.findall(text.casefold()) if _matters(word)}


def _matters(word: str) -> bool:
    return len(word) >= _SHORTEST_WORD or has_figure(word)


def has_figure(word: str) -> bool:
    return any(character.isdigit() for character in word)
