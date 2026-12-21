"""Opt-in end-to-end check against a local Ollama server.

Deselected by default. Run with `uv run pytest -m ollama -q` after `ollama pull qwen3:8b`.
"""

import pytest
from convosim.conversation.prompts import SYSTEM_SPEAKER
from convosim.providers.registry import create_provider, load_provider_configs
from convosim.scenario_io import resolve_parameters
from convosim.simulation import run_simulation
from convosim.templates import load_template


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
