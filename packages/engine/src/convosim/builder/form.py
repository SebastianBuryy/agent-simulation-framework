"""The form a model fills in for a draft, and how it becomes a scenario.

The form asks only for what needs imagination. Everything that has one right
answer, such as the success rule, is added here.
"""

import re
import unicodedata
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

from convosim.models import (
    TRAITS,
    Condition,
    Limits,
    OutcomeSpec,
    Persona,
    Scenario,
    Strategy,
    SuccessRule,
    TraitRange,
)
from convosim.models.traits import HIGHEST_LEVEL, LOWEST_LEVEL, TraitName

GOAL = "goal_met"
_JOINS_LATER_AT = 4
# Room to ask, object, answer and decide. With 12, drafts ran out of turns before a decision.
_MAX_TURNS = 16
# Small models write the form's own key into the text, as in "The main_person has been studying".
_OWN_KEY = re.compile(r"\b(?:the )?main_person\b", re.IGNORECASE)
_NO_ROLE = "the one who asked to talk"
# Ends of a sentence, also in Chinese, Hindi and Arabic.
_ENDS = (".", "!", "?", "\u2026", "\u3002", "\uff01", "\uff1f", "\u0964", "\u061f")

# What code writes around the model's words in every draft. The hints look for it.
WAITS_FOR = "It is enough to hear this, or something as good: "
WHEN_TO_AGREE = (
    " Do not reveal this. Once it has been said, agree as far as the limit allows. If it is "
    "missing or dodged, ask once more and then refuse."
)
HOLDS = "True if this holds by the end: "

type _Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

type _Level = Annotated[int, Field(ge=LOWEST_LEVEL, le=HIGHEST_LEVEL)]


class _Form(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MainPerson(_Form):
    name: _Text
    role: _Text
    background: _Text = Field(description="What everyone in the conversation knows about them.")
    private_facts: _Text = Field(
        description="By name: what they want, why, and the least they would accept."
    )


class Other(_Form):
    name: _Text
    role: _Text
    background: _Text = Field(description="What everyone in the conversation knows about them.")
    wants: _Text = Field(
        description="By name: what this person wants for themselves. It differs from what "
        "main_person wants, or there would be nothing to discuss."
    )
    # Without a field for the objection, models wrote it as the limit. The limit was then a refusal
    # of the goal itself, and nothing main_person said could change it.
    first_objection: _Text = Field(description="By name: why this person says no at first.")
    limit: _Text = Field(
        description="By name: what this person will not do even once they are convinced, and why. "
        "What the goal asks of them must stay possible."
    )
    would_change_their_mind: _Text = Field(
        description="By name: the specific thing that would move this person. It must be something "
        "main_person can say, show or offer during this conversation, not homework for later."
    )
    # Asked for here because the model fills the form in order. Asked for with main_person, it was
    # written before anyone knew what the others needed to hear. A quote gets the facts themselves.
    # Asked what main_person can bring up, small models write that some data exists.
    main_person_tells_them: _Text = Field(
        description="The words main_person says to give this person exactly that, in the first "
        "person. One or two sentences with the actual figures, dates or offer in them."
    )
    moods: list[_Text] = Field(
        min_length=2,
        max_length=3,
        description="States they could be in on the day, such as 'rushed between meetings'.",
    )
    warmth: _Level = Field(description="How warm they usually are, from 1 (cold) to 5 (warm).")
    patience: _Level = Field(description="From 1 (short-tempered) to 5 (very patient).")
    openness: _Level = Field(description="From 1 (set in their ways) to 5 (open-minded).")
    directness: _Level = Field(description="From 1 (only hints at problems) to 5 (blunt).")
    joins_later: bool = Field(description="True only if they are brought in part-way through.")


class Approach(_Form):
    name: _Text = Field(description="Two to four words, such as 'Market data first'. No numbering.")
    instructions: _Text = Field(description="How to open, what to stress and what to avoid.")


class Goal(_Form):
    statement: _Text = Field(
        description="What is true by the end if it went well for main_person, by name, such as "
        "'Dana agreed to a raise of 10% or more'. A reader must be able to check it."
    )
    needs_agreement: bool = Field(
        description="True if the goal is only met when the other side says yes to something. "
        "False if main_person only has news to give."
    )


class DraftForm(_Form):
    title: _Text = Field(
        description="What main_person does, in three to six words, such as 'Ask for a raise'."
    )
    situation: _Text = Field(
        description="Two or three sentences in the third person, using names. Only what everyone "
        "in the conversation already knows, so not what main_person plans to say."
    )
    main_person: MainPerson
    # The model fills the form in order, and the others' limits have to leave room for the goal.
    goal: Goal
    others: list[Other] = Field(min_length=1, max_length=3)
    approaches: list[Approach] = Field(min_length=2, max_length=3)
    endings: list[_Text] = Field(
        min_length=2,
        max_length=4,
        description="Different ways it could end, two or three words each, good and bad.",
    )


def field_guide() -> str:
    """Lists what to write in each field.

    Ollama uses a schema only to constrain the reply, so the model never reads the
    descriptions in it. They have to be in the prompt as well.
    """
    sections = {
        "": DraftForm,
        "main_person": MainPerson,
        "goal": Goal,
        "others": Other,
        "approaches": Approach,
    }
    return "\n".join(
        f"- {f'{section}.' if section else ''}{name}: {field.description}"
        for section, form in sections.items()
        for name, field in form.model_fields.items()
        if field.description
    )


def to_scenario(form: DraftForm) -> Scenario:
    """Builds the scenario. Raises `ValueError` when the form contradicts itself."""
    form = DraftForm.model_validate(_with_name(form.model_dump(), form.main_person.name))
    me = form.main_person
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
            private_brief=_own_brief(form),
            traits=dict(OWN_TRAITS),
        ),
        counterparts=[
            _persona(other, is_late=other.joins_later and not (everyone_is_late and index == 0))
            for index, other in enumerate(form.others)
        ],
        strategies=[
            Strategy(name=_without_number(a.name, position), instructions=a.instructions)
            for position, a in enumerate(form.approaches, start=1)
        ],
        outcomes=_outcomes(form),
        limits=Limits(max_turns=_MAX_TURNS),
        success_rule=SuccessRule(all_of=[Condition(outcome=GOAL, op="==", value=True)]),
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


def _own_brief(form: DraftForm) -> str:
    me = form.main_person
    goal = f"{me.name}'s goal: {_sentence(form.goal.statement)}"
    if form.goal.needs_agreement:
        goal += " Ask for it in plain words before the end."
    return "\n".join(
        [
            _sentence(me.private_facts),
            f"What {me.name} can bring up:",
            *(f"- To {o.name}: {_sentence(o.main_person_tells_them)}" for o in form.others),
            goal,
        ]
    )


def _persona(other: Other, *, is_late: bool) -> Persona:
    # Each person is told the very words that main_person has for them. Left to compare these with
    # what they want to hear, they always found a difference and never agreed.
    brief = (
        f"What {other.name} wants: {_sentence(other.wants)}\n"
        f"Why {other.name} says no at first: {_sentence(other.first_objection)} "
        "Say so before agreeing to anything.\n"
        f"{other.name}'s limit: {_sentence(other.limit)}\n"
        f"What would change {other.name}'s mind: {_sentence(other.would_change_their_mind)} "
        f"{WAITS_FOR}{_sentence(other.main_person_tells_them)}{WHEN_TO_AGREE}"
    )
    return Persona(
        name=other.name,
        role=other.role,
        public_profile=other.background,
        private_brief=brief,
        moods=other.moods,
        # The model gives the usual level. The range makes every run a slightly different person.
        traits={name: TraitRange.around(getattr(other, name)) for name in TRAITS},
        joins_at_turn=_JOINS_LATER_AT if is_late else 0,
    )


def _outcomes(form: DraftForm) -> list[OutcomeSpec]:
    endings = list(dict.fromkeys(_identifier(ending) or ending for ending in form.endings))
    return [
        OutcomeSpec(
            name=GOAL,
            description=f"{HOLDS}{_sentence(form.goal.statement)}",
            type="boolean",
            without_agreement=[False] if form.goal.needs_agreement else None,
        ),
        OutcomeSpec(
            name="ending",
            description="The option that best describes how the conversation ended.",
            type="category",
            categories=endings,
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
    ]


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
