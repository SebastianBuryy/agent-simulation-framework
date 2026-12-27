"""Turns a filled-in form into a scenario, adding everything that has one right answer."""

import re
import unicodedata
from collections.abc import Sequence

from pydantic import JsonValue

from convosim.builder.facts import without_giving_away, without_repeats
from convosim.builder.form import DraftForm, Other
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
# Ends of a sentence, also in Chinese, Hindi and Arabic.
_ENDS = (".", "!", "?", "\u2026", "\u3002", "\uff01", "\uff1f", "\u0964", "\u061f")

LIMIT = "The most that can be agreed to is this: "
NO_REPEATS = (
    "Bring these up one at a time, where they fit. If one does not convince someone, do not say "
    "it again. Ask what is holding them back, or bring up something else."
)
NO_FACTS = (
    "What {name} can bring up: nothing has been given yet. Do not make anything up. Ask what is "
    "holding the other person back."
)
SETTLES = "Only if that is refused, {name} would settle for this: "
HOLDS = "True if this holds by the end: "


def with_real_name(form: DraftForm) -> DraftForm:
    """Puts the user's name wherever the model left the form's own key."""
    return DraftForm.model_validate(_with_name(form.model_dump(), _own_name(form)))


def to_convince(form: DraftForm) -> list[Other]:
    """Everyone who is not on the user's side. Somebody has to be, whatever the form says."""
    return [o for o in form.others if not o.on_main_persons_side] or form.others


def to_scenario(form: DraftForm, *, guesses: Sequence[str] = ()) -> Scenario:
    """Builds the scenario from the form. `guesses` are its texts that the user did not tell us.

    Raises `ValueError` when the form contradicts itself.
    """
    me = form.main_person
    least = _least(form)
    others = to_convince(form)
    # Someone has to be there from the start, whatever the form says.
    everyone_is_late = all(other.joins_later for other in form.others)
    return Scenario(
        id=_identifier(form.title) or "scenario",
        title=form.title,
        situation=form.situation,
        protagonist=Persona(
            name=me.name,
            role=me.role if me.role != me.name else _NO_ROLE,
            public_profile=me.background or me.role,
            private_brief=_own_brief(form),
            traits=dict(OWN_TRAITS),
        ),
        counterparts=[
            _persona(
                other,
                form,
                has_to_be_convinced=other in others,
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
        guesses=[_sentence(guess) for guess in guesses],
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


def _own_brief(form: DraftForm) -> str:
    me = form.main_person
    goal = f"{me.name}'s goal: {_sentence(form.goal.statement)}"
    if form.goal.needs_agreement:
        goal += " Ask for it in plain words before the end."
    least = _least(form)
    facts = without_giving_away(
        without_repeats(form.facts),
        # A fallback offered too early is all they get, and a worry is theirs to find out.
        [least or "", *(other.real_worry for other in to_convince(form))],
    )
    arguments = [NO_FACTS.format(name=me.name)]
    if facts:
        points = [f"- {_sentence(fact)}" for fact in facts]
        arguments = [f"What {me.name} can bring up:", *points, NO_REPEATS]
    return "\n".join(
        [
            _sentence(me.wants),
            *([_sentence(me.why)] if me.why else []),
            *([f"{SETTLES.format(name=me.name)}{_sentence(least)}"] if least else []),
            *arguments,
            goal,
        ]
    )


def _persona(other: Other, form: DraftForm, *, has_to_be_convinced: bool, is_late: bool) -> Persona:
    return Persona(
        name=other.name,
        role=other.role,
        public_profile=other.background,
        private_brief=_brief(other, form) if has_to_be_convinced else _ally_brief(other, form),
        # Nobody is told which words would win them over. When both sides had them, every approach
        # worked on everyone.
        reason=_sentence(other.first_objection) if has_to_be_convinced else "",
        worry=_sentence(other.real_worry) if has_to_be_convinced else "",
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


def _brief(other: Other, form: DraftForm) -> str:
    # Written here because models cannot be trusted with it. Whether asked for or checked
    # afterwards, their limits kept ruling out the goal, and no conversation could then succeed.
    wants = f"What {other.name} wants: {_sentence(other.wants)}"
    if not form.goal.needs_agreement:
        return wants
    return f"{wants}\n{other.name}'s limit: {LIMIT}{_sentence(form.goal.statement)}"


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
