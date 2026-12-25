"""Builds the deterministic odds report from a batch of finished runs."""

import math
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from itertools import groupby

from pydantic import BaseModel, ConfigDict

from convosim.analysis.game_plan import Advice, GamePlan, build_plan
from convosim.analysis.stats import (
    NumericSummary,
    differs_clearly,
    summarise_numeric,
    wilson_interval,
)
from convosim.analysis.themes import ObjectionTheme
from convosim.models import Run, Scenario, Usage
from convosim.stopping import MAX_RUNS_PER_STRATEGY

_MAX_LISTED = 5
_PUNCTUATION = re.compile(r"[^\w\s]")
_DISCLAIMER = "Results are from simulated conversations, not predictions of real outcomes."


class StrategyReport(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    strategy: str
    runs_total: int
    runs_scored: int
    successes: int
    success_rate: float | None
    interval: tuple[float, float]
    numeric: dict[str, NumericSummary]
    categorical: dict[str, dict[str, int]]
    top_objections: list[tuple[str, int]]
    failure_points: list[str]
    status_counts: dict[str, int]
    # Missed the goal, but ended in something the user would accept.
    compromises: int = 0


class Report(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    scenario_title: str
    strategies: list[StrategyReport]
    comparison_note: str
    usage: Usage
    objection_themes: list[ObjectionTheme] = []
    plan: GamePlan | None = None
    disclaimer: str = _DISCLAIMER


def build_report(
    scenario: Scenario,
    runs: Sequence[Run],
    themes: Sequence[ObjectionTheme] = (),
    advice: Advice | None = None,
) -> Report:
    """Summarises `runs` per strategy. Pure and deterministic."""
    by_strategy = sorted(runs, key=lambda run: run.strategy)
    strategies = [
        _strategy_report(scenario, name, list(group))
        for name, group in groupby(by_strategy, key=lambda run: run.strategy)
    ]
    strategies.sort(key=_ranking)
    return Report(
        scenario_title=scenario.title,
        strategies=strategies,
        comparison_note=_comparison_note(strategies),
        usage=sum((run.usage for run in runs), start=Usage()),
        objection_themes=list(themes),
        plan=build_plan(scenario, runs, advice),
    )


def _ranking(report: StrategyReport) -> tuple[bool, float, str]:
    rate = report.success_rate
    return (rate is None, -(rate or 0.0), report.strategy)


def _strategy_report(scenario: Scenario, name: str, runs: list[Run]) -> StrategyReport:
    scored = [run for run in runs if run.status == "completed" and run.success is not None]
    successes = sum(1 for run in scored if run.success)
    return StrategyReport(
        strategy=name,
        runs_total=len(runs),
        runs_scored=len(scored),
        successes=successes,
        compromises=sum(run.compromise for run in scored),
        success_rate=successes / len(scored) if scored else None,
        interval=wilson_interval(successes, len(scored)),
        numeric=_numeric_summaries(scenario, scored),
        categorical=_categorical_counts(scenario, scored),
        top_objections=_top_objections(scored),
        failure_points=_failure_points(scored),
        status_counts=dict(Counter(run.status for run in runs)),
    )


def _numeric_summaries(scenario: Scenario, scored: Sequence[Run]) -> dict[str, NumericSummary]:
    summaries: dict[str, NumericSummary] = {}
    for spec in scenario.outcomes:
        if spec.type != "number":
            continue
        values = [
            float(value)
            for run in scored
            if isinstance(value := run.outcome_values.get(spec.name), int | float)
            and not isinstance(value, bool)
        ]
        if summary := summarise_numeric(values):
            summaries[spec.name] = summary
    return summaries


def _categorical_counts(scenario: Scenario, scored: Sequence[Run]) -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {}
    for spec in scenario.outcomes:
        if spec.type not in ("boolean", "category"):
            continue
        labels = [
            str(value).lower() if isinstance(value, bool) else str(value)
            for run in scored
            if (value := run.outcome_values.get(spec.name)) is not None
        ]
        if labels:
            counts[spec.name] = dict(Counter(labels))
    return counts


def _top_objections(scored: Iterable[Run]) -> list[tuple[str, int]]:
    counts: Counter[str] = Counter()
    wording: dict[str, str] = {}
    for run in scored:
        for objection in run.analysis.objections if run.analysis else ():
            key = " ".join(_PUNCTUATION.sub("", objection.lower()).split())
            if key:
                counts[key] += 1
                wording.setdefault(key, objection)
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [(wording[key], count) for key, count in ranked[:_MAX_LISTED]]


def _failure_points(scored: Iterable[Run]) -> list[str]:
    reasons = (
        run.analysis.turning_point.reason
        for run in scored
        if run.success is False and run.analysis and run.analysis.turning_point
    )
    return list(dict.fromkeys(reasons))[:_MAX_LISTED]


def _comparison_note(strategies: Sequence[StrategyReport]) -> str:
    """Compares the best strategy with each of the others."""
    ranked = [s for s in strategies if s.success_rate is not None]
    if len(ranked) < 2:
        return ""
    best, second = ranked[0], ranked[1]
    # The best is only known afterwards, so any pair could have been the one compared.
    pairs = math.comb(len(ranked), 2)
    beaten = [
        other
        for other in ranked[1:]
        if differs_clearly(
            (best.successes, best.runs_scored),
            (other.successes, other.runs_scored),
            comparisons=pairs,
        )
    ]
    notes: list[str] = []
    if second not in beaten:
        notes.append(
            f"{best.strategy} and {second.strategy} are not clearly different at this "
            f"sample size ({best.runs_scored} vs {second.runs_scored} scored runs)."
        )
        if best.runs_total < MAX_RUNS_PER_STRATEGY:
            notes.append("Run more to separate them.")
    if beaten:
        names = _listed([other.strategy for other in beaten])
        notes.append(f"{best.strategy} clearly outperforms {names} in simulation.")
    return " ".join(notes)


def _listed(names: Sequence[str]) -> str:
    *others, last = names
    return f"{', '.join(others)} and {last}" if others else last
