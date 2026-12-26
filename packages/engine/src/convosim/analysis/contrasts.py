"""Finds the traits that made a clear difference to how conversations went."""

from collections.abc import Sequence

from pydantic import BaseModel

from convosim.analysis.stats import differs_clearly
from convosim.models import Run, Scenario
from convosim.models.traits import TraitName


class Contrast(BaseModel):
    """A trait that made a clear difference: goals met at its lower and at its upper levels."""

    person: str
    trait: TraitName
    low_met: int
    low_runs: int
    high_met: int
    high_runs: int


def find_contrasts(scenario: Scenario, scored: Sequence[Run]) -> list[Contrast]:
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
