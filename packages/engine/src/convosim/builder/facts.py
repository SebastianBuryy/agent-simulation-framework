"""Keeps a list of facts free of repetition, and of what is better left unsaid."""

from collections.abc import Iterable

from convosim.wording import has_figure, telling_words

# A fact with fewer new words than this only puts earlier ones together.
_ENOUGH_NEW = 0.25
# A fact with this share of a text's words says the same in a longer sentence, such as "Alex
# suspects that ...". Texts with fewer words than this are too short to tell.
_GIVES_AWAY = 0.75
_FEWEST_WORDS = 3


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


def without_giving_away(facts: Iterable[str], hidden: Iterable[str]) -> list[str]:
    """Drops every fact that tells one of the `hidden` texts."""
    secrets = [words for text in hidden if len(words := telling_words(text)) >= _FEWEST_WORDS]
    return [
        fact
        for fact in facts
        if all(len(words & telling_words(fact)) / len(words) < _GIVES_AWAY for words in secrets)
    ]
