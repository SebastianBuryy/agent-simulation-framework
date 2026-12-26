"""Finds the results that clearly belong to one strategy, and the people whose mood mattered."""

import math
from collections.abc import Sequence
from itertools import combinations

from pydantic import BaseModel

from convosim.analysis.stats import differs_clearly
from convosim.models import Run, Scenario


class Distinction(BaseModel):
    """A result that one strategy led to clearly more often than all the others together."""

    strategy: str
    outcome: str
    value: str
    count: int
    runs: int
    other_count: int
    other_runs: int


def find_distinctions(scenario: Scenario, scored: Sequence[Run]) -> list[Distinction]:
    """Compares every category of every strategy with the rest, in the order of the scenario."""
    strategies = list(dict.fromkeys(run.strategy for run in scored))
    if len(strategies) < 2:
        return []
    values = [
        (spec.name, value)
        for spec in scenario.outcomes
        if spec.type == "category"
        for value in spec.categories or []
    ]
    found: list[Distinction] = []
    for strategy in strategies:
        own = [run for run in scored if run.strategy == strategy]
        others = [run for run in scored if run.strategy != strategy]
        for outcome, value in values:
            count = sum(run.outcome_values.get(outcome) == value for run in own)
            other_count = sum(run.outcome_values.get(outcome) == value for run in others)
            is_more = count * len(others) > other_count * len(own)
            if is_more and differs_clearly(
                (count, len(own)),
                (other_count, len(others)),
                comparisons=len(strategies) * len(values),
            ):
                found.append(
                    Distinction(
                        strategy=strategy,
                        outcome=outcome,
                        value=value,
                        count=count,
                        runs=len(own),
                        other_count=other_count,
                        other_runs=len(others),
                    )
                )
    return found


def find_telling_moods(scenario: Scenario, scored: Sequence[Run]) -> list[str]:
    """The people whose mood clearly changed how often the goal was met."""
    moods = {
        person.name: [m for m in person.moods if m.strip()] for person in scenario.counterparts
    }
    pairs = sum(math.comb(len(own), 2) for own in moods.values())

    def met(name: str, mood: str) -> tuple[int, int]:
        results = [run.success is True for run in scored if run.moods.get(name) == mood]
        return sum(results), len(results)

    return [
        name
        for name, own in moods.items()
        if any(
            differs_clearly(met(name, one), met(name, other), comparisons=pairs)
            for one, other in combinations(own, 2)
        )
    ]
