"""Finds what is worth saying again in the real conversation.

Code cuts the conversations into exchanges and the model only picks among them, so every quote
was said in a conversation.
"""

import re
from collections.abc import Iterable, Sequence

from pydantic import BaseModel, ConfigDict

from convosim.analysis.exchanges import Check, Exchange, choose_exchange, find_exchanges
from convosim.analysis.exchanges import max_calls as max_calls_per_choice
from convosim.analysis.plan_prompts import (
    CALM,
    COMPROMISE_INSTRUCTIONS,
    CONCERN_INSTRUCTIONS,
    GAVE_GROUND,
    NEWS_INSTRUCTIONS,
    REQUEST_INSTRUCTIONS,
    SETTLED,
    not_yet_offered,
    raised,
)
from convosim.analysis.themes import ObjectionTheme
from convosim.models import Run, Scenario
from convosim.providers.base import Provider

MAX_ANSWERS = 4
# The recommended approach comes first. The others only help out where it has nothing good.
_ROUNDS = 2
_WORD = re.compile(r"[a-z]{4,}")


class Answer(BaseModel):
    """A common objection. `exchange` is None when no good reply turned up."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    concern: str
    also: list[str] = []
    """Other objections that get the same answer."""
    run_ids: list[str]
    exchange: Exchange | None = None


class Advice(BaseModel):
    """The part of a plan that takes a model to find."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    answers: list[Answer] = []
    request: Exchange | None = None
    """You asking for what you want and getting it, or giving the news when that is the goal."""
    fallback: Exchange | None = None
    """You settling for a compromise you would accept, for when the goal is out of reach."""


def max_calls() -> int:
    """The most calls that finding advice can take."""
    checks = [GAVE_GROUND, not_yet_offered("", "")]
    per_answer = max_calls_per_choice([raised(""), *checks])
    return _ROUNDS * (per_answer * MAX_ANSWERS + max_calls_per_choice(checks) * 2)


async def find_advice(
    scenario: Scenario,
    runs: Sequence[Run],
    themes: Sequence[ObjectionTheme],
    provider: Provider,
    *,
    model: str | None = None,
) -> Advice:
    """Finds a reply to each of the most common objections, and good ways to ask for the goal
    and to settle for less.

    A plan has to hold together, so its quotes come from the approach that did best wherever
    that has a good one. Makes at most `max_calls()` calls. Lets provider and budget errors
    through.
    """
    me = scenario.protagonist.name
    best = best_strategy(runs)
    exchanges = {run.id: find_exchanges(run, me) for run in runs if run.success or run.compromise}
    if not needs_agreement(scenario):
        # Someone who joins later, such as HR, helps to give the news.
        told = {person.name for person in scenario.counterparts if person.joins_at_turn == 0}
        exchanges = {
            run_id: [e for e in found if e.before.speaker in told]
            for run_id, found in exchanges.items()
        }
    met = _by_approach((run for run in runs if run.success), best)
    settled = _by_approach((run for run in runs if run.compromise), best)

    async def choose(
        rounds: Iterable[Sequence[Exchange]], instructions: str, checks: Sequence[Check]
    ) -> Exchange | None:
        for candidates in rounds:
            if choice := await choose_exchange(
                candidates, instructions, me, checks, provider, model
            ):
                return choice
        return None

    goal = " ".join(outcome.description for outcome in scenario.outcomes[:1])
    fallback = None
    if needs_agreement(scenario):
        checks = [GAVE_GROUND, not_yet_offered(me, goal)]
        request = await choose(
            [[e for run in group for e in _agreeing(run, exchanges[run.id])] for group in met],
            REQUEST_INSTRUCTIONS.format(me=me, goal=goal),
            checks,
        )
        if scenario.compromise:
            fallback = await choose(
                [
                    [e for run in group for e in _agreeing(run, exchanges[run.id])]
                    for group in settled
                ],
                COMPROMISE_INSTRUCTIONS.format(me=me, least=scenario.compromise.statement),
                [GAVE_GROUND],
            )
    else:
        checks = [SETTLED, CALM]
        # The news comes early, and shock is no sign that it was given badly.
        request = await choose(
            [[exchanges[run.id][0] for run in group if exchanges[run.id]] for group in met],
            NEWS_INSTRUCTIONS.format(me=me, goal=goal),
            [],
        )
    used = [choice.said for choice in (request, fallback) if choice]
    answers: list[Answer] = []

    def replies(group: Sequence[Run], theme: ObjectionTheme) -> list[Exchange]:
        found = [
            e
            for run in group
            if run.id in theme.run_ids
            for e in _before_agreement(run, exchanges[run.id])
            if e.said not in used
        ]
        return _related(found, " ".join([theme.label, *theme.examples]))

    # One after the other, so that the same exchange does not answer two objections.
    for theme in themes[:MAX_ANSWERS]:
        # Replies that led to the goal come first. Those that led to a compromise fill the gaps.
        choice = await choose(
            [
                replies(won, theme) or replies(lesser, theme)
                for won, lesser in zip(met, settled, strict=True)
            ],
            CONCERN_INSTRUCTIONS.format(me=me, concern=theme.label),
            [raised(theme.label), *checks],
        )
        if choice:
            used.append(choice.said)
        answers.append(Answer(concern=theme.label, run_ids=theme.run_ids, exchange=choice))
    return Advice(answers=answers, request=request, fallback=fallback)


def needs_agreement(scenario: Scenario) -> bool:
    return any(outcome.without_agreement for outcome in scenario.outcomes)


def as_example(run: Run) -> tuple[bool, int, str]:
    """Best examples first. An early yes is often half-hearted unless the talk also ended there."""
    return (run.ended_naturally is not True, len(run.turns), run.id)


def best_strategy(runs: Iterable[Run]) -> str | None:
    """The approach that met the goal most often. Compromises decide between equals."""
    scored = [run for run in runs if run.success is not None]
    rates: dict[str, tuple[float, float]] = {}
    for name in sorted({run.strategy for run in scored}):
        group = [run for run in scored if run.strategy == name]
        rates[name] = (
            sum(run.success is True for run in group) / len(group),
            sum(run.compromise for run in group) / len(group),
        )
    best = max(rates, key=lambda name: rates[name], default=None)
    return best if best is not None and any(rates[best]) else None


def _by_approach(runs: Iterable[Run], best: str | None) -> tuple[list[Run], list[Run]]:
    """The conversations with the best approach and those with the others, best examples first."""
    ordered = sorted(runs, key=as_example)
    return (
        [run for run in ordered if run.strategy == best],
        [run for run in ordered if run.strategy != best],
    )


def _agreeing(run: Run, exchanges: Sequence[Exchange]) -> list[Exchange]:
    """The last two exchanges up to the agreement. The yes that the judge cites may only
    confirm an earlier one."""
    agreement = run.analysis.agreement if run.analysis else None
    if agreement is None:
        return []
    return [e for e in exchanges if e.reaction.turn_index <= agreement.acceptance_turn][-2:]


def _before_agreement(run: Run, exchanges: Sequence[Exchange]) -> list[Exchange]:
    agreement = run.analysis.agreement if run.analysis else None
    if agreement is None:
        return list(exchanges)
    return [e for e in exchanges if e.before.turn_index < agreement.acceptance_turn]


def _related(exchanges: Sequence[Exchange], concern: str) -> list[Exchange]:
    """The exchanges that open with words of the concern, most of them first."""
    wanted = set(_WORD.findall(concern.lower()))
    shared = [len(wanted & set(_WORD.findall(e.before.text.lower()))) for e in exchanges]
    order = sorted(range(len(exchanges)), key=lambda index: -shared[index])
    return [exchanges[index] for index in order]
