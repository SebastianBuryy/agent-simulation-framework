"""Turns finished conversations into what to say in the real one.

Code cuts the conversations into exchanges and the model only picks among them, so every quote
in a plan was said in a conversation.
"""

import re
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from convosim.analysis.exchanges import (
    Exchange,
    Moment,
    choose_exchange,
    find_exchanges,
    spoken_turns,
    to_moment,
)
from convosim.analysis.exchanges import max_calls as max_calls_per_choice
from convosim.analysis.plan_prompts import (
    CALM,
    CONCERN_INSTRUCTIONS,
    GAVE_GROUND,
    NEWS_INSTRUCTIONS,
    REQUEST_INSTRUCTIONS,
    SETTLED,
    not_yet_offered,
)
from convosim.analysis.stats import NumericSummary, differs_clearly, summarise_numeric
from convosim.analysis.themes import ObjectionTheme
from convosim.models import Run, Scenario
from convosim.models.traits import TraitName
from convosim.providers.base import Provider

MAX_ANSWERS = 4
_MAX_OPENINGS = 2
# Below this rate, the best approach still fails more often than it works.
_ENOUGH = 0.5
_WORD = re.compile(r"[a-z]{4,}")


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
    """You asking for what you want and getting it, or giving the news when that is the goal."""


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
    needs_agreement: bool
    """Whether the goal is to get someone to agree, rather than to tell them something."""
    caution: str | None
    """Why to be careful with this plan, if there is a reason."""
    openings: list[Moment]
    contrasts: list[Contrast]
    targets: dict[str, NumericSummary]


def max_calls() -> int:
    """The most calls that finding advice can take."""
    checks = [GAVE_GROUND, not_yet_offered("", "")]
    return max_calls_per_choice(checks) * (MAX_ANSWERS + 1)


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
    exchanges = {run.id: find_exchanges(run, me) for run in met}
    if not _needs_agreement(scenario):
        # Someone who joins later, such as HR, helps to give the news.
        told = {person.name for person in scenario.counterparts if person.joins_at_turn == 0}
        exchanges = {
            run_id: [e for e in found if e.before.speaker in told]
            for run_id, found in exchanges.items()
        }
    goal = " ".join(outcome.description for outcome in scenario.outcomes[:1])
    ordered = sorted(met, key=_as_example)
    if _needs_agreement(scenario):
        checks = [GAVE_GROUND, not_yet_offered(me, goal)]
        request = await choose_exchange(
            [e for run in ordered for e in _agreeing(run, exchanges[run.id])],
            REQUEST_INSTRUCTIONS.format(me=me, goal=goal),
            me,
            checks,
            provider,
            model,
        )
    else:
        checks = [SETTLED, CALM]
        # The news comes early, and shock is no sign that it was given badly.
        request = await choose_exchange(
            [exchanges[run.id][0] for run in ordered if exchanges[run.id]],
            NEWS_INSTRUCTIONS.format(me=me, goal=goal),
            me,
            [],
            provider,
            model,
        )
    used = [request.said] if request else []
    answers: list[Answer] = []
    # One after the other, so that the same exchange does not answer two objections.
    for theme in themes[:MAX_ANSWERS]:
        found = [
            e
            for run in met
            if run.id in theme.run_ids
            for e in _before_agreement(run, exchanges[run.id])
            if e.said not in used
        ]
        related = _related(found, " ".join([theme.label, *theme.examples]))
        instructions = CONCERN_INSTRUCTIONS.format(me=me, concern=theme.label)
        answer = Answer(concern=theme.label, run_ids=theme.run_ids)
        if choice := await choose_exchange(related, instructions, me, checks, provider, model):
            answer.exchange = choice
            used.append(choice.said)
        answers.append(answer)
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
        to_moment(run, turn)
        for run in sorted((run for run in wins if run.strategy == best), key=_as_example)
        if (turn := next((t for t in spoken_turns(run) if t.speaker == me), None))
    ]
    advice = advice or Advice()
    return GamePlan(
        answers=advice.answers,
        request=advice.request,
        strategy=best,
        needs_agreement=_needs_agreement(scenario),
        caution=_caution(best, scored),
        openings=openings[:_MAX_OPENINGS],
        contrasts=_contrasts(scenario, scored),
        targets=_targets(scenario, wins),
    )


def _needs_agreement(scenario: Scenario) -> bool:
    return any(outcome.without_agreement for outcome in scenario.outcomes)


def _caution(best: str | None, scored: Sequence[Run]) -> str | None:
    results = [run.success is True for run in scored if run.strategy == best]
    if not results or sum(results) / len(results) >= _ENOUGH:
        return None
    return (
        f"Even the best approach met the goal in only {sum(results)} of {len(results)} "
        "conversations, so treat this as a starting point. Try another approach, or check that "
        "what you ask for is within their reach."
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
