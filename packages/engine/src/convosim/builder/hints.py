"""Points out where a scenario is too thin to give meaningful odds. Uses no model."""

import re
from collections.abc import Iterator
from difflib import SequenceMatcher
from itertools import combinations

from pydantic import BaseModel

from convosim.builder.assemble import GOAL, HOLDS, LIMIT, NO_FACTS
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
        *_guesses(scenario),
        *_no_case(scenario),
        *_approaches(scenario),
        *_outcomes(scenario),
        *_old_names(scenario),
        *_old_goal(scenario),
    ]


def _people(scenario: Scenario) -> Iterator[Hint]:
    for index, person in enumerate(scenario.counterparts):
        if not person.reason.strip() and len(person.private_brief.strip()) < _SHORTEST_BRIEF:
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


def _guesses(scenario: Scenario) -> Iterator[Hint]:
    for index, person in enumerate(scenario.counterparts):
        if person.reason in scenario.guesses:
            yield Hint(
                field=f"counterparts.{index}.reason",
                message=f"This is a guess, because you did not say what {person.name} has against "
                "it. Change it if you know better.",
            )
        if person.worry in scenario.guesses:
            yield Hint(
                field=f"counterparts.{index}.worry",
                message=f"This is a guess, because you did not say what might worry {person.name}. "
                "Change it if you know better.",
            )


def _no_case(scenario: Scenario) -> Iterator[Hint]:
    me = scenario.protagonist
    if NO_FACTS.format(name=me.name) in me.private_brief:
        yield Hint(
            field="protagonist.private_brief",
            message="Nothing in here speaks for you yet, so every approach has little to say. Add "
            "what has happened, what you have done and what you can offer.",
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


# A draft has every name and the goal in more than one place. The next two find a brief that an edit
# elsewhere has left behind.


def _old_names(scenario: Scenario) -> Iterator[Hint]:
    others = [(f"counterparts.{i}", p, "wants") for i, p in enumerate(scenario.counterparts)]
    for path, person, heading in [("protagonist", scenario.protagonist, "can bring up"), *others]:
        name, brief = person.name.strip(), person.private_brief
        drafted = re.search(rf"^What (.+?) {heading}:", brief, re.MULTILINE)
        if not name or not drafted or f"What {name} {heading}:" in brief:
            continue
        old, new = set(drafted[1].split()), set(name.split())
        # Tom and Tom Baker are plainly the same person.
        if not (old <= new or new <= old):
            yield Hint(
                field=f"{path}.private_brief",
                message=f"This is still about {drafted[1]}. Write {name} here and wherever else "
                f"{drafted[1]} is named.",
            )


def _old_goal(scenario: Scenario) -> Iterator[Hint]:
    brief = scenario.protagonist.private_brief
    _, is_drafted, line = brief.rpartition("'s goal: ")
    pursued = line.partition("\n")[0].partition(" Ask for it ")[0]
    judged = [o.description.removeprefix(HOLDS) for o in scenario.outcomes if o.name == GOAL]
    for goal in judged:
        if is_drafted and not _has(goal, pursued) and not _has(brief, goal):
            yield Hint(
                field="protagonist.private_brief",
                message="The goal in here is not the one that conversations are judged by. Use "
                "the same words in both.",
            )


def _has(text: str, part: str) -> bool:
    """Whether `part` is still in `text`. How its last sentence ends does not matter."""
    return part.rstrip(" .") in text


def _own_part(person: Persona) -> str:
    """The brief without the sentences that every draft shares."""
    lines = [*person.private_brief.splitlines(), person.reason, person.worry]
    return "\n".join(line for line in lines if LIMIT not in line)


def _is_same(first: str, second: str) -> bool:
    words = [_WORDS.findall(text.casefold()) for text in (first, second)]
    # By default, whatever is common in a text of 200 items or more would not count as a match.
    matcher = SequenceMatcher(None, *words, autojunk=False)
    return matcher.quick_ratio() >= _SAME and matcher.ratio() >= _SAME
