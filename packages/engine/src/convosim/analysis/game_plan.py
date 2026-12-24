"""Turns finished conversations into what to say in the real one.

Code cuts the conversations into exchanges and the model only picks among them, so every quote
in a plan was said in a conversation.
"""

import re
from collections.abc import Sequence
from itertools import pairwise
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field

from convosim.analysis.agreement import is_quoted
from convosim.analysis.stats import NumericSummary, differs_clearly, summarise_numeric
from convosim.analysis.themes import ObjectionTheme
from convosim.conversation.cleaning import strip_reasoning
from convosim.conversation.prompts import SYSTEM_SPEAKER
from convosim.models import Run, Scenario, Turn
from convosim.models.traits import TraitName
from convosim.providers.base import ChatMessage, Provider

Reaction = Literal["won_over", "softer", "same", "harder"]

MAX_ANSWERS = 4
_MAX_OPENINGS = 2
_MAX_ATTEMPTS = 3
# Ollama gives each request 4096 tokens by default and silently cuts off the rest.
_MAX_WORDS = 1500
# A short list, because the model mostly looks at the end of a long one.
_MAX_CHOICES = 8
_WORD = re.compile(r"[a-z]{4,}")

_REACTION_INSTRUCTIONS = (
    "reaction: how the last message of that exchange takes it. won_over if they agree or accept, "
    "softer if they give some ground or show interest, same if nothing changes, harder if they "
    "are more annoyed, more guarded or change the subject.\n"
)
_KEY_INSTRUCTIONS = (
    "key: the one sentence of {me}'s message in that exchange that matters most, copied exactly. "
    "It must be something {me} says, not the others."
)
_CONCERN_INSTRUCTIONS = (
    "Below are numbered exchanges from conversations in which {me} got what they wanted. The "
    'others often had this concern: "{concern}". Pick the exchange in which they raise that '
    "concern and {me} answers it best. A good answer gives a fact, an offer or a way out, and "
    "the reaction to it is softer than what came before. An answer that only repeats the "
    "request is a poor one.\n"
    "exchange: its number.\n" + _REACTION_INSTRUCTIONS + _KEY_INSTRUCTIONS
)
_REQUEST_INSTRUCTIONS = (
    "Below are numbered exchanges from conversations in which {me} got what they wanted: "
    "{goal}\n"
    "Pick the exchange in which {me} asks for it most plainly and gets the clearest yes.\n"
    "exchange: its number.\n" + _REACTION_INSTRUCTIONS + _KEY_INSTRUCTIONS
)
_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "exchange": {"type": "integer"},
        "reaction": {"type": "string", "enum": list(get_args(Reaction))},
        "key": {"type": "string"},
    },
    "required": ["exchange", "reaction", "key"],
    "additionalProperties": False,
}


class Moment(BaseModel):
    """A message, and where to find it."""

    run_id: str
    turn_index: int
    speaker: str
    text: str


class Exchange(BaseModel):
    """What they said, what you answered and what they said to that."""

    before: Moment
    said: Moment
    reaction: Moment
    key: str
    """The sentence of `said` that mattered most."""


class Answer(BaseModel):
    """A common objection. `exchange` is None when no good reply turned up."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    concern: str
    run_ids: list[str]
    exchange: Exchange | None = None


class Advice(BaseModel):
    """The part of a plan that takes a model to find."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    answers: list[Answer] = []
    request: Exchange | None = None
    """You asking for what you want, and getting it."""


class Contrast(BaseModel):
    """A trait that made a clear difference: goals met at its lower and at its upper levels."""

    person: str
    trait: TraitName
    low_met: int
    low_runs: int
    high_met: int
    high_runs: int


class GamePlan(Advice):
    """What to do in the real conversation. `strategy` is None if nothing met the goal."""

    strategy: str | None
    openings: list[Moment]
    contrasts: list[Contrast]
    targets: dict[str, NumericSummary]


class _Pick(BaseModel):
    exchange: int
    reaction: Reaction
    key: str = Field(min_length=1)


def max_calls() -> int:
    """The most calls that finding advice can take."""
    return _MAX_ATTEMPTS * (MAX_ANSWERS + 1)


async def find_advice(
    scenario: Scenario,
    runs: Sequence[Run],
    themes: Sequence[ObjectionTheme],
    provider: Provider,
    *,
    model: str | None = None,
) -> Advice:
    """Finds a reply to each of the most common objections and a good way to ask for the goal.

    Makes at most `max_calls()` calls. Lets provider and budget errors through.
    """
    me = scenario.protagonist.name
    met = [run for run in runs if run.success]
    exchanges = {run.id: _exchanges(run, me) for run in met}
    used: list[Moment] = []
    answers: list[Answer] = []
    # One after the other, so that the same exchange does not answer two objections.
    for theme in themes[:MAX_ANSWERS]:
        found = [
            e for run_id in theme.run_ids for e in exchanges.get(run_id, []) if e.said not in used
        ]
        related = _related(found, " ".join([theme.label, *theme.examples]))
        instructions = _CONCERN_INSTRUCTIONS.format(me=me, concern=theme.label)
        answer = Answer(concern=theme.label, run_ids=theme.run_ids)
        if choice := await _choose(related, instructions, provider, model):
            answer.exchange = choice
            used.append(choice.said)
        answers.append(answer)

    goal = " ".join(outcome.description for outcome in scenario.outcomes[:1])
    instructions = _REQUEST_INSTRUCTIONS.format(me=me, goal=goal)
    agreed = [e for run in sorted(met, key=_as_example) for e in _agreeing(run, exchanges[run.id])]
    request = await _choose(agreed, instructions, provider, model)
    return Advice(answers=answers, request=request)


def build_plan(
    scenario: Scenario, runs: Sequence[Run], advice: Advice | None = None
) -> GamePlan | None:
    """Adds what code can find to `advice`. Returns None when no run was scored."""
    scored = [run for run in runs if run.success is not None]
    if not scored:
        return None
    best = _best_strategy(scored)
    wins = [run for run in scored if run.success]
    me = scenario.protagonist.name
    openings = [
        _moment(run, turn)
        for run in sorted((run for run in wins if run.strategy == best), key=_as_example)
        if (turn := next((t for t in _spoken(run) if t.speaker == me), None))
    ]
    advice = advice or Advice()
    return GamePlan(
        answers=advice.answers,
        request=advice.request,
        strategy=best,
        openings=openings[:_MAX_OPENINGS],
        contrasts=_contrasts(scenario, scored),
        targets=_targets(scenario, wins),
    )


def _as_example(run: Run) -> tuple[bool, int, str]:
    """Best examples first. An early yes is often half-hearted unless the talk also ended there."""
    return (run.ended_naturally is not True, len(run.turns), run.id)


def _contrasts(scenario: Scenario, scored: Sequence[Run]) -> list[Contrast]:
    """Compares the lower and upper levels of every trait that varied."""
    varied: list[tuple[str, TraitName, float]] = [
        (person.name, name, (trait.low + trait.high) / 2)
        for person in scenario.participants()
        for name, trait in person.traits.items()
        if trait.varies
    ]
    contrasts: list[Contrast] = []
    for person, trait, middle in varied:
        levels = [
            (level, run.success is True)
            for run in scored
            if (level := run.traits.get(person, {}).get(trait)) is not None
        ]
        low = [met for level, met in levels if level < middle]
        high = [met for level, met in levels if level > middle]
        if differs_clearly((sum(low), len(low)), (sum(high), len(high)), comparisons=len(varied)):
            contrasts.append(
                Contrast(
                    person=person,
                    trait=trait,
                    low_met=sum(low),
                    low_runs=len(low),
                    high_met=sum(high),
                    high_runs=len(high),
                )
            )
    return contrasts


def _best_strategy(scored: Sequence[Run]) -> str | None:
    rates: dict[str, float] = {}
    for name in sorted({run.strategy for run in scored}):
        results = [run.success is True for run in scored if run.strategy == name]
        rates[name] = sum(results) / len(results)
    best = max(rates, key=lambda name: rates[name])
    return best if rates[best] > 0 else None


def _targets(scenario: Scenario, wins: Sequence[Run]) -> dict[str, NumericSummary]:
    targets: dict[str, NumericSummary] = {}
    for outcome in scenario.outcomes:
        if outcome.type != "number":
            continue
        values = [
            float(value)
            for run in wins
            if isinstance(value := run.outcome_values.get(outcome.name), int | float)
        ]
        if summary := summarise_numeric(values):
            targets[outcome.name] = summary
    return targets


def _exchanges(run: Run, me: str) -> list[Exchange]:
    """Every message of yours that came between two messages by others."""
    spoken = _spoken(run)
    return [
        Exchange(before=_moment(run, a), said=_moment(run, b), reaction=_moment(run, c), key=b.text)
        for (a, b), (_, c) in pairwise(pairwise(spoken))
        if b.speaker == me and a.speaker != me and c.speaker != me
    ]


def _agreeing(run: Run, exchanges: Sequence[Exchange]) -> list[Exchange]:
    """The last two exchanges up to the agreement. The yes that the judge cites may only
    confirm an earlier one."""
    agreement = run.analysis.agreement if run.analysis else None
    if agreement is None:
        return []
    return [e for e in exchanges if e.reaction.turn_index <= agreement.acceptance_turn][-2:]


def _related(exchanges: Sequence[Exchange], concern: str) -> list[Exchange]:
    """The exchanges that open with words of the concern, most of them first."""
    wanted = set(_WORD.findall(concern.lower()))
    shared = [len(wanted & set(_WORD.findall(e.before.text.lower()))) for e in exchanges]
    order = sorted(range(len(exchanges)), key=lambda index: -shared[index])
    return [exchanges[index] for index in order]


async def _choose(
    exchanges: Sequence[Exchange], instructions: str, provider: Provider, model: str | None
) -> Exchange | None:
    """The exchange the model picks, or None when no reply is usable."""
    blocks: list[str] = []
    words = 0
    for number, exchange in enumerate(exchanges[:_MAX_CHOICES]):
        lines = (exchange.before, exchange.said, exchange.reaction)
        block = "\n".join([f"#{number}", *(f"{line.speaker}: {line.text}" for line in lines)])
        words += len(block.split())
        if words > _MAX_WORDS:
            break
        blocks.append(block)
    if not blocks:
        return None
    first: list[ChatMessage] = [
        ChatMessage(role="system", content=instructions),
        ChatMessage(role="user", content="\n\n".join(blocks)),
    ]
    messages = first
    for _ in range(_MAX_ATTEMPTS):
        completion = await provider.complete(
            messages, model=model, temperature=0.0, json_schema=_SCHEMA
        )
        try:
            pick = _Pick.model_validate_json(strip_reasoning(completion.text).strip())
            if not 0 <= pick.exchange < len(blocks):
                raise ValueError(f"exchange: there is no #{pick.exchange}")
            if pick.reaction not in ("won_over", "softer"):
                raise ValueError(f"exchange: #{pick.exchange} did not help, so pick another")
            chosen = exchanges[pick.exchange]
            if not is_quoted(pick.key, chosen.said.text):
                raise ValueError(
                    f"key: copy a sentence from what {chosen.said.speaker} says in #{pick.exchange}"
                )
        except ValueError as exc:
            messages = [
                *first,
                ChatMessage(role="assistant", content=completion.text),
                ChatMessage(role="user", content=f"Invalid: {exc}. Return corrected JSON only."),
            ]
            continue
        return chosen.model_copy(update={"key": pick.key.strip()})
    return None


def _spoken(run: Run) -> list[Turn]:
    return [turn for turn in run.turns if turn.speaker != SYSTEM_SPEAKER]


def _moment(run: Run, turn: Turn) -> Moment:
    return Moment(run_id=run.id, turn_index=turn.index, speaker=turn.speaker, text=turn.text)
