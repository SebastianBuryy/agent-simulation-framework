"""Keeps a list of facts free of repetition."""

import re
from collections.abc import Iterable

_WORD = re.compile(r"\w+")
_SHORTEST_WORD = 4
# A fact with fewer new words than this only puts earlier ones together.
_ENOUGH_NEW = 0.25


def without_repeats(facts: Iterable[str]) -> list[str]:
    """Drops every fact that says nothing the ones before it did not. A new figure always counts."""
    kept: list[str] = []
    known: set[str] = set()
    for fact in facts:
        words = {word for word in _WORD.findall(fact.casefold()) if _matters(word)}
        new = words - known
        has_figure = any(character.isdigit() for word in new for character in word)
        if has_figure or not words or len(new) / len(words) >= _ENOUGH_NEW:
            kept.append(fact)
            known |= words
    return kept


def _matters(word: str) -> bool:
    return len(word) >= _SHORTEST_WORD or any(character.isdigit() for character in word)
