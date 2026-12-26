"""Keeps a list of facts free of repetition."""

from collections.abc import Iterable

from convosim.wording import has_figure, telling_words

# A fact with fewer new words than this only puts earlier ones together.
_ENOUGH_NEW = 0.25


def without_repeats(facts: Iterable[str]) -> list[str]:
    """Drops every fact that says nothing the ones before it did not. A new figure always counts."""
    kept: list[str] = []
    known: set[str] = set()
    for fact in facts:
        words = telling_words(fact)
        new = words - known
        if any(map(has_figure, new)) or not words or len(new) / len(words) >= _ENOUGH_NEW:
            kept.append(fact)
            known |= words
    return kept
