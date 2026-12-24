"""Points out where a scenario is too thin to give meaningful odds. Uses no model."""

import re
from collections.abc import Iterator
from difflib import SequenceMatcher
from itertools import combinations

from pydantic import BaseModel

from convosim.builder.form import WAITS_FOR, WHEN_TO_AGREE
from convosim.models import Persona, Scenario

_SHORTEST_BRIEF = 60
_SAME = 0.8
_VAGUE_NAMES = frozenset({"result", "outcome", "success", "end", "status"})
# Words, or single characters in scripts that put no spaces between words.
_WORDS = re.compile(r"[^\W\u3040-\u9fff]+|[\u3040-\u9fff]")


class Hint(BaseModel):
    """Advice about one field, such as `counterparts.0.private_brief`."""

    field: str
    message: str


def find_hints(scenario: Scenario) -> list[Hint]:
    return [
        *_people(scenario),
        *_approaches(scenario),
        *_outcomes(scenario),
    ]


def _people(scenario: Scenario) -> Iterator[Hint]:
    for index, person in enumerate(scenario.counterparts):
        if len(person.private_brief.strip()) < _SHORTEST_BRIEF:
            yield Hint(
                field=f"counterparts.{index}.private_brief",
                message=f"Say what {person.name} wants and what holds them back. Without a "
                "reason to resist, they will agree to almost anything.",
            )
        has_moods = any(mood.strip() for mood in person.moods)
        if not has_moods and not any(trait.varies for trait in person.traits.values()):
            yield Hint(
                field=f"counterparts.{index}.traits",
                message=f"{person.name} is the same in every conversation. Let a trait vary, to "
                "rehearse with more than one version of them.",
            )
    for (_, first), (index, second) in combinations(enumerate(scenario.counterparts), 2):
        if _is_same(_own_part(first), _own_part(second)):
            yield Hint(
                field=f"counterparts.{index}.private_brief",
                message=f"{second.name} wants the same as {first.name}. Give them their own "
                "view, or leave one of them out.",
            )


def _approaches(scenario: Scenario) -> Iterator[Hint]:
    if len(scenario.strategies) == 1:
        yield Hint(field="strategies", message="Add a second approach to compare this one with.")
    for (_, first), (index, second) in combinations(enumerate(scenario.strategies), 2):
        if _is_same(first.instructions, second.instructions):
            yield Hint(
                field=f"strategies.{index}.instructions",
                message=f"This is nearly the same as “{first.name}”, so their results will be too.",
            )


def _outcomes(scenario: Scenario) -> Iterator[Hint]:
    for index, outcome in enumerate(scenario.outcomes):
        if outcome.name in _VAGUE_NAMES:
            yield Hint(
                field=f"outcomes.{index}.name",
                message=f"“{outcome.name}” could mean anything. Name what is being decided.",
            )


def _own_part(person: Persona) -> str:
    """The brief without the sentences that every draft shares."""
    return person.private_brief.replace(WAITS_FOR, "").replace(WHEN_TO_AGREE, "")


def _is_same(first: str, second: str) -> bool:
    words = [_WORDS.findall(text.casefold()) for text in (first, second)]
    # By default, whatever is common in a text of 200 items or more would not count as a match.
    matcher = SequenceMatcher(None, *words, autojunk=False)
    return matcher.quick_ratio() >= _SAME and matcher.ratio() >= _SAME
