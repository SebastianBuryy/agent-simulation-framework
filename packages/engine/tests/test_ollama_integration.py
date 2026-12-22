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
from convosim.models import Turn
from convosim.providers.registry import create_provider, load_provider_configs
from convosim.scenario_io import resolve_parameters
from convosim.simulation import run_simulation
from convosim.templates import load_template

JUDGE_CASES = Path(__file__).parent / "data" / "judge_cases.json"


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
