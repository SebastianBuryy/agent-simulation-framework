"""Opt-in end-to-end check against a local Ollama server.

Deselected by default. Run with `uv run pytest -m ollama -q` after `ollama pull gemma4:e4b-it-qat`.
"""

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from convosim.analysis.judge import judge_run
from convosim.conversation.prompts import SYSTEM_SPEAKER
from convosim.models import Scenario, Turn
from convosim.providers.registry import create_provider, load_provider_configs
from convosim.scenario_io import resolve_parameters
from convosim.simulation import run_simulation
from convosim.templates import load_template

JUDGE_CASES = Path(__file__).parent / "data" / "judge_cases.json"
GOAL_CASES = JUDGE_CASES.with_name("judge_goal_cases.json")

# It misses a yes that is followed by talk of something else. Borderline cases vary between runs.
MOST_MISSED_GOALS = 2


@pytest.mark.ollama
async def test_salary_against_ollama() -> None:
    scenario = resolve_parameters(load_template("salary_negotiation"), {})
    provider = create_provider(load_provider_configs()["ollama"])

    result = await run_simulation(scenario, provider, runs_per_strategy=1)

    completed = [run for run in result.runs if run.status == "completed"]
    assert len(result.runs) == 4
    assert len(completed) >= 3
    for run in completed:
        spoken = [turn for turn in run.turns if turn.speaker != SYSTEM_SPEAKER]
        assert len(spoken) >= 2
        assert run.outcome_values.get("agreement_reached") is not None


@pytest.mark.ollama
async def test_judge_separates_offers_from_agreements() -> None:
    """Scores the judge on transcripts whose real outcome was labelled by hand."""
    scenario = resolve_parameters(load_template("salary_negotiation"), {})
    provider = create_provider(load_provider_configs()["ollama"])
    cases = json.loads(JUDGE_CASES.read_text(encoding="utf-8"))

    async def reported_raise(case: dict[str, Any]) -> float | None:
        turns = [Turn.model_validate(turn) for turn in case["turns"]]
        values = (await judge_run(scenario, turns, provider)).outcome_values
        return float(values["final_raise_percent"] or 0) if values["agreement_reached"] else None

    try:
        reported = await asyncio.gather(*(reported_raise(case) for case in cases))
    finally:
        await provider.aclose()

    wrong = {
        case["name"]: got
        for case, got in zip(cases, reported, strict=True)
        if got != pytest.approx(case["agreed_raise"], abs=0.6)
    }
    assert len(wrong) <= 1, wrong


@pytest.mark.ollama
async def test_judge_never_invents_success() -> None:
    """Scores the judge on labelled rehearsals of drafted scenarios and of a template."""
    data = json.loads(GOAL_CASES.read_text(encoding="utf-8"))
    scenarios = {name: Scenario.model_validate(raw) for name, raw in data["scenarios"].items()}
    scenarios["parent_driving"] = resolve_parameters(load_template("parent_driving"), {})
    provider = create_provider(load_provider_configs()["ollama"])

    async def goal_met(case: dict[str, Any]) -> bool:
        turns = [Turn.model_validate(turn) for turn in case["turns"]]
        scenario = scenarios[case["scenario"]]
        result = await judge_run(scenario, turns, provider)
        return result.outcome_values[scenario.outcomes[0].name] is True

    try:
        reported = await asyncio.gather(*(goal_met(case) for case in data["cases"]))
    finally:
        await provider.aclose()

    pairs = list(zip(data["cases"], reported, strict=True))
    invented = [case["name"] for case, met in pairs if met and not case["goal_met"]]
    missed = [case["name"] for case, met in pairs if not met and case["goal_met"]]
    assert not invented
    assert len(missed) <= MOST_MISSED_GOALS, missed
