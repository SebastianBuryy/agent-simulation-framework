"""Turns a filled-in form into a scenario, adding everything that has one right answer."""

import re
import unicodedata
from collections.abc import Mapping

from pydantic import JsonValue

from convosim.builder.form import DraftForm, Other
from convosim.builder.lines import Lines
from convosim.models import (
    TRAITS,
    Compromise,
    Condition,
    Limits,
    OutcomeSpec,
    Persona,
    Scenario,
    Strategy,
    SuccessRule,
    TraitRange,
)
from convosim.models.traits import TraitName

GOAL = "goal_met"
MINIMUM = "minimum_met"
_JOINS_LATER_AT = 4
# Room to object, answer, get to the real worry and decide. The templates need this many too.
_MAX_TURNS = 20
# Small models write the form's own key into the text, as in "The main_person has been studying".
_OWN_KEY = re.compile(r"\b(?:the )?main[_ ]person\b", re.IGNORECASE)
# One more than the others there can be, so that one is always free.
_SPARE_NAMES = ("Alex", "Sam", "Robin", "Kim")
_NO_ROLE = "the one who asked to talk"
# "Alex says, 'I can pay half.'" The quote has to run to the end.
_REPORTED = re.compile(
    r"[^\"'\u201c\u2018\u00ab]{1,40}[,:]\s*[\"'\u201c\u2018\u00ab](?P<words>.+)[\"'\u201d\u2019\u00bb]\.?",
    re.DOTALL,
)
# Ends of a sentence, also in Chinese, Hindi and Arabic.
_ENDS = (".", "!", "?", "\u2026", "\u3002", "\uff01", "\uff1f", "\u0964", "\u061f")

# What code writes around the model's words in every draft. The hints look for the first three.
WAITS_FOR = "It is enough to hear this, or something as good: "
AND_FOR = " And for what is really behind it: "
KEEP_SECRET = " Do not reveal this."
WHEN_TO_AGREE = (
    " Never quote it or ask for it word for word. Other words that mean the same count. If only "
    "one of the two has been dealt with, say what still bothers you. Once both have, that is "
    "enough: do not ask for more plans, proof or guarantees, and agree as far as the limit allows. "
    "You may still be unhappy about it. If you asked twice and they are still missing or dodged, "
    "refuse."
)
WHEN_TO_ACCEPT = (
    " Never quote it or ask for it word for word. Other words that mean the same count. If only "
    "one of the two has been dealt with, say what still bothers you. Once both have, that is "
    "enough: you take the news in, even if it hurts, and talk about what comes next. If you asked "
    "twice and they are still missing or dodged, you stay upset and end the conversation."
)
LIMIT = "Can agree to this once convinced, but to nothing beyond it: "
NO_REPEATS = (
    "Bring these up one at a time, where they fit. If one does not convince someone, do not say "
    "it again. Ask what is holding them back, or bring up something else."
)
HOLDS = "True if this holds by the end: "


def with_real_name(form: DraftForm) -> DraftForm:
    """Puts the user's name wherever the model left the form's own key."""
    return DraftForm.model_validate(_with_name(form.model_dump(), _own_name(form)))


def to_convince(form: DraftForm) -> list[Other]:
    """Everyone who is not on the user's side. Somebody has to be, whatever the form says."""
    return [o for o in form.others if not o.on_main_persons_side] or form.others


def to_scenario(form: DraftForm, lines: Mapping[str, Lines]) -> Scenario:
    """Builds the scenario from the form and what the user can say to each person, by name.

    Raises `ValueError` when the form contradicts itself.
    """
    me = form.main_person
    least = _least(form)
    # Someone has to be there from the start, whatever the form says.
    everyone_is_late = all(other.joins_later for other in form.others)
    return Scenario(
        id=_identifier(form.title) or "scenario",
        title=form.title,
        situation=form.situation,
        protagonist=Persona(
            name=me.name,
            role=me.role if me.role != me.name else _NO_ROLE,
            public_profile=me.background,
            private_brief=_own_brief(form, lines),
            traits=dict(OWN_TRAITS),
        ),
        counterparts=[
            _persona(
                other,
                form,
                lines.get(other.name),
                is_late=other.joins_later and not (everyone_is_late and index == 0),
            )
            for index, other in enumerate(form.others)
        ],
        strategies=[
            Strategy(name=_without_number(a.name, position), instructions=a.instructions)
            for position, a in enumerate(form.approaches, start=1)
        ],
        outcomes=_outcomes(form),
        limits=Limits(max_turns=_MAX_TURNS),
        success_rule=_holds(GOAL),
        compromise=Compromise(statement=_sentence(least), rule=_holds(MINIMUM)) if least else None,
    )


# How you come across is what you can most easily change on the day.
OWN_TRAITS: dict[TraitName, TraitRange] = {
    "warmth": TraitRange.around(3),
    "directness": TraitRange.around(3),
}


def _with_name(value: JsonValue, name: str) -> JsonValue:
    """Puts the name in place of `main_person`, which means nothing outside the form."""
    if isinstance(value, str):
        return _OWN_KEY.sub(lambda _: name, value)
    if isinstance(value, list):
        return [_with_name(item, name) for item in value]
    if isinstance(value, dict):
        return {key: _with_name(item, name) for key, item in value.items()}
    return value


def _own_name(form: DraftForm) -> str:
    """The user's name, or an ordinary one if the model left the form's own key there."""
    if not _OWN_KEY.fullmatch(form.main_person.name):
        return form.main_person.name
    taken = {word.casefold() for other in form.others for word in other.name.split()}
    return next(name for name in _SPARE_NAMES if name.casefold() not in taken)


def _own_brief(form: DraftForm, lines: Mapping[str, Lines]) -> str:
    me = form.main_person
    goal = f"{me.name}'s goal: {_sentence(form.goal.statement)}"
    if form.goal.needs_agreement:
        goal += " Ask for it in plain words before the end."
    others = to_convince(form)
    return "\n".join(
        [
            _sentence(me.private_facts),
            f"What {me.name} can bring up:",
            *(f"- {_sentence(fact)}" for fact in form.facts),
            *(
                f"- When {o.name} objects, this counts most: {_sentence(lines[o.name].fact)}"
                for o in others
            ),
            *(
                f"- When it is clear what really worries {o.name}, {me.name} can offer: "
                f'"{_spoken(lines[o.name].offer)}"'
                for o in others
            ),
            NO_REPEATS,
            goal,
        ]
    )


def _persona(other: Other, form: DraftForm, lines: Lines | None, *, is_late: bool) -> Persona:
    return Persona(
        name=other.name,
        role=other.role,
        public_profile=other.background,
        private_brief=_brief(other, form, lines) if lines else _ally_brief(other, form),
        moods=other.moods,
        # The model gives the usual level. The range makes every run a slightly different person.
        traits={name: TraitRange.around(getattr(other, name)) for name in TRAITS},
        joins_at_turn=_JOINS_LATER_AT if is_late else 0,
    )


def _ally_brief(ally: Other, form: DraftForm) -> str:
    me = form.main_person.name
    return (
        f"What {ally.name} wants: {_sentence(ally.wants)}\n"
        f"What {ally.name} thinks: {_sentence(ally.first_objection)}\n"
        f"{ally.name} is on {me}'s side and wants this too: {_sentence(form.goal.statement)} "
        f"{ally.name} backs {me} up in their own words and does not argue with {me}."
    )


def _brief(other: Other, form: DraftForm, lines: Lines) -> str:
    # Written here because models cannot be trusted with it. Whether asked for or checked
    # afterwards, their limits kept ruling out the goal, and no conversation could then succeed.
    goal = _sentence(form.goal.statement)
    limit = f"{other.name}'s limit: {LIMIT}{goal}\n" if form.goal.needs_agreement else ""
    # Each person is told the very words that main_person has for them. Left to compare these with
    # what they want to hear, they always found a difference and never agreed.
    return (
        f"What {other.name} wants: {_sentence(other.wants)}\n"
        f"Why {other.name} says no at first: {_sentence(other.first_objection)} "
        "Say so before agreeing to anything.\n"
        f"What is really behind it: {_sentence(other.real_worry)} Only hint at this at first. "
        "Say it plainly when asked what the problem is, or once the first reason is answered.\n"
        f"{limit}"
        f"What would change {other.name}'s mind: "
        f"{WAITS_FOR}{_sentence(lines.fact)}"
        f"{AND_FOR}{_spoken(lines.offer)}"
        f"{KEEP_SECRET}{WHEN_TO_AGREE if form.goal.needs_agreement else WHEN_TO_ACCEPT}"
    )


def _holds(outcome: str) -> SuccessRule:
    return SuccessRule(all_of=[Condition(outcome=outcome, op="==", value=True)])


def _least(form: DraftForm) -> str | None:
    """What the user would settle for, unless that is the goal itself."""
    least = form.goal.least
    return least if least and _sentence(least) != _sentence(form.goal.statement) else None


def _outcomes(form: DraftForm) -> list[OutcomeSpec]:
    met = _options(form.endings_if_met)
    not_met = [
        ending
        for ending in _options([form.ending_without_agreement, *form.endings_if_not])
        if ending not in met
    ]
    if not not_met:
        raise ValueError("ending_without_agreement: has to differ from endings_if_met")
    needs_yes = form.goal.needs_agreement
    said_by = _who_must_agree(form) if needs_yes else None

    def holds(name: str, statement: str) -> OutcomeSpec:
        return OutcomeSpec(
            name=name,
            description=f"{HOLDS}{_sentence(statement)}",
            type="boolean",
            without_agreement=[False] if needs_yes else None,
            said_by=said_by,
        )

    least = _least(form)
    return [
        holds(GOAL, form.goal.statement),
        OutcomeSpec(
            name="ending",
            description="The option that best describes how the conversation ended.",
            type="category",
            categories=[*met, *not_met],
            without_agreement=list(not_met) if needs_yes else None,
        ),
        OutcomeSpec(
            name="relationship_tone",
            description=(
                f"The tone between {form.main_person.name} and the others at the end. "
                "Use positive if "
                "warm and constructive, neutral if businesslike, and strained if tense."
            ),
            type="category",
            categories=["positive", "neutral", "strained"],
        ),
        *([holds(MINIMUM, least)] if least else []),
    ]


def _options(endings: list[str]) -> list[str]:
    return list(dict.fromkeys(_identifier(ending) or ending for ending in endings))


def _who_must_agree(form: DraftForm) -> list[str] | None:
    """Everyone whose yes is needed, if there are several. One yes is checked anyway."""
    people = [other.name for other in form.others if other.has_to_agree]
    return people if len(people) > 1 else None


def _spoken(text: str) -> str:
    """Takes off "Alex says, '...'", which small models put around words to be said."""
    quoted = _REPORTED.fullmatch(text)
    return _sentence(quoted["words"] if quoted else text)


def _sentence(text: str) -> str:
    ends = text.rstrip("\"'\u201d\u2019").endswith(_ENDS)
    return text if ends else f"{text}."


def _without_number(name: str, position: int) -> str:
    """Takes off the number small models give an approach, but keeps that of "90-day trial"."""
    number = rf"(?:(?:approach|option|strategy)\s*)?{position}\s*(?:[:.)](?!\d)|-\s)\s*"
    return re.sub(rf"^{number}", "", name, flags=re.IGNORECASE) or name


def _identifier(text: str) -> str:
    """Joins the words of any language with underscores, such as `agreed_to_a_trial`."""
    kept = (c if unicodedata.category(c)[0] in "LMN" else " " for c in text.lower())
    return "_".join("".join(kept).split())
