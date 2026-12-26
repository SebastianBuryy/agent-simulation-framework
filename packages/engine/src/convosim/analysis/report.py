"""Builds the deterministic odds report from a batch of finished runs."""

import math
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from itertools import groupby

from pydantic import BaseModel, ConfigDict

from convosim.analysis.advice import Advice
from convosim.analysis.distinctions import Distinction, find_distinctions, find_telling_moods
from convosim.analysis.game_plan import GamePlan, build_plan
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
    distinctions: list[Distinction] = []
    # The people whose mood clearly changed how often the goal was met.
    telling_moods: list[str] = []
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
    scored = _scored(runs)
    return Report(
        scenario_title=scenario.title,
        strategies=strategies,
        comparison_note=_comparison_note(strategies),
        usage=sum((run.usage for run in runs), start=Usage()),
        objection_themes=list(themes),
        plan=build_plan(scenario, runs, advice),
        distinctions=find_distinctions(scenario, scored),
        telling_moods=find_telling_moods(scenario, scored),
    )


def _scored(runs: Iterable[Run]) -> list[Run]:
    return [run for run in runs if run.status == "completed" and run.success is not None]


def _ranking(report: StrategyReport) -> tuple[bool, float, str]:
    rate = report.success_rate
    return (rate is None, -(rate or 0.0), report.strategy)


def _strategy_report(scenario: Scenario, name: str, runs: list[Run]) -> StrategyReport:
    scored = _scored(runs)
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
    """Names the best strategy and says how sure its lead over each of the others is."""
    ranked = [s for s in strategies if s.success_rate is not None]
    if len(ranked) < 2:
        return ""
    best, *others = ranked
    if best.successes == 0:
        return "No approach met the goal in simulation, so none can be recommended over another."
    # The best is only known afterwards, so any pair could have been the one compared.
    pairs = math.comb(len(ranked), 2)
    beaten = [
        other
        for other in others
        if differs_clearly(
            (best.successes, best.runs_scored),
            (other.successes, other.runs_scored),
            comparisons=pairs,
        )
    ]
    level = [other for other in others if other.success_rate == best.success_rate]
    close = [other for other in others if other not in beaten]
    if level:
        notes = [
            f"No approach did best in simulation: {_with_counts([best, *level])} came out level, "
            "so they are not clearly different."
        ]
    elif beaten:
        notes = [
            f"{best.strategy} met the goal most often in simulation, clearly more than "
            f"{_with_counts(beaten)}."
        ]
        if close:
            notes.append(f"Its lead over {_with_counts(close)} is too small to be sure of.")
    else:
        notes = [
            f"{best.strategy} met the goal most often in simulation, but its lead over "
            f"{_with_counts(close)} is too small to be sure of."
        ]
    if close and best.runs_total < MAX_RUNS_PER_STRATEGY:
        notes.append("Run more to separate them.")
    if level and beaten:
        notes.append(f"{best.strategy} was clearly better than {_with_counts(beaten)}.")
    return " ".join(notes)


def _with_counts(strategies: Sequence[StrategyReport]) -> str:
    return _listed([f"{s.strategy} ({s.successes} of {s.runs_scored})" for s in strategies])


def _listed(names: Sequence[str]) -> str:
    *others, last = names
    return f"{', '.join(others)} and {last}" if others else last
