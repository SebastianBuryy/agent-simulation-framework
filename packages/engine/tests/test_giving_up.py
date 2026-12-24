"""When a simulation should stop because nothing works, and when it should carry on."""

import asyncio
import json
from collections import Counter
from collections.abc import Callable, Sequence
from typing import Any

import pytest
from convosim import stopping
from convosim.models import Run, RunStatus, Scenario
from convosim.providers.base import ChatMessage, Completion, ProviderError
from convosim.providers.fake import FakeProvider, default_fake_responder
from convosim.scenario_io import resolve_parameters
from convosim.simulation import SimulationResult, run_simulation

RUNS = 25
DOWN = "Cannot reach provider 'fake'"


@pytest.fixture
def scenario(minimal_scenario: Scenario) -> Scenario:
    return resolve_parameters(minimal_scenario, {})


@pytest.fixture
def impatient(monkeypatch: pytest.MonkeyPatch) -> None:
    """Counts failures only, so that a test need not wait."""
    monkeypatch.setattr(stopping, "_SILENCE_S", 0.0)
    monkeypatch.setattr(stopping, "_NO_RESULT_S", 0.0)


def provider_that_fails(when: Callable[[int, bool], str | None]) -> FakeProvider:
    """Asks `when` before each call, with its number and whether it is for the judge.

    The answer is the error to raise, a broken reply that starts with a bracket, or None.
    """
    calls = 0

    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        nonlocal calls
        calls += 1
        problem = when(calls, json_schema is not None)
        if problem is None:
            return default_fake_responder(messages, model, json_schema)
        if problem.startswith("{"):
            return problem
        raise ProviderError(problem)

    return FakeProvider(respond)


def statuses(result: SimulationResult) -> Counter[str]:
    return Counter(run.status for run in result.runs)


@pytest.mark.usefixtures("impatient")
async def test_stops_when_the_server_never_answers(scenario: Scenario) -> None:
    provider = provider_that_fails(lambda call, is_judge: DOWN)

    result = await run_simulation(scenario, provider, runs_per_strategy=RUNS)

    assert len(provider.calls) <= 3
    assert statuses(result)["aborted"] >= 2 * RUNS - 3
    assert result.stopped_because is not None
    assert DOWN in result.stopped_because
    assert result.runs[-1].error == result.stopped_because


async def test_a_short_outage_does_not_stop_it(scenario: Scenario) -> None:
    provider = provider_that_fails(lambda call, is_judge: DOWN if call <= 20 else None)

    result = await run_simulation(scenario, provider, runs_per_strategy=RUNS)

    assert statuses(result) == {"failed": 20, "completed": 2 * RUNS - 20}
    assert result.stopped_because is None


@pytest.mark.usefixtures("impatient")
async def test_now_and_then_a_failure_does_not_stop_it(scenario: Scenario) -> None:
    provider = provider_that_fails(lambda call, is_judge: DOWN if call % 15 == 0 else None)

    result = await run_simulation(scenario, provider, runs_per_strategy=RUNS)

    assert statuses(result)["failed"] > 10
    assert statuses(result)["aborted"] == 0


@pytest.mark.usefixtures("impatient")
async def test_keeps_the_results_from_before_the_server_went_away(scenario: Scenario) -> None:
    provider = provider_that_fails(lambda call, is_judge: DOWN if call > 100 else None)

    result = await run_simulation(scenario, provider, runs_per_strategy=RUNS)

    found = statuses(result)
    assert found["completed"] >= 8
    assert sum(strategy.runs_scored for strategy in result.report.strategies) == found["completed"]
    assert found["aborted"] > 0
    # Grouping the objections would only be another wait for the same server.
    assert len(provider.calls) == 100 + found["failed"]


async def test_stops_when_no_verdict_can_be_read(
    scenario: Scenario, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(stopping, "_NO_RESULT_S", 0.0)
    provider = provider_that_fails(lambda call, is_judge: "{broken" if is_judge else None)

    result = await run_simulation(scenario, provider, runs_per_strategy=RUNS)

    assert 10 <= statuses(result)["extraction_failed"] <= 11
    assert statuses(result)["aborted"] == 2 * RUNS - statuses(result)["extraction_failed"]


@pytest.mark.usefixtures("impatient")
async def test_unreadable_verdicts_do_not_stop_a_simulation_with_results(
    scenario: Scenario,
) -> None:
    provider = provider_that_fails(
        lambda call, is_judge: "{broken" if is_judge and call > 40 else None
    )

    result = await run_simulation(scenario, provider, runs_per_strategy=RUNS)

    assert statuses(result)["completed"] > 0
    assert statuses(result)["extraction_failed"] > 20
    assert statuses(result)["aborted"] == 0


async def test_a_grouping_step_that_breaks_does_not_cost_the_results(scenario: Scenario) -> None:
    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        if json_schema is None:
            return default_fake_responder(messages, model, json_schema)
        if "themes" in json_schema["properties"]:
            raise AttributeError("'str' object has no attribute 'choices'")
        reply = json.loads(default_fake_responder(messages, model, json_schema))
        return json.dumps({**reply, "objections": ["Too expensive", "Bad timing"]})

    result = await run_simulation(scenario, FakeProvider(respond), runs_per_strategy=2)

    assert statuses(result) == {"completed": 4}
    assert result.report.objection_themes == []


class Clock:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.now = 1000.0
        monkeypatch.setattr(stopping, "_clock", lambda: self.now)


def ended(status: RunStatus) -> Run:
    return Run(id="r", strategy="s", seed=0, status=status, error="timed out")


def test_two_failures_are_enough_when_nothing_has_answered_for_a_while(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = Clock(monkeypatch)
    watch = stopping.FailureWatch()
    clock.now += 240
    watch.record(ended("failed"))
    assert watch.reason is None
    watch.record(ended("failed"))
    assert watch.reason == "Stopped early, because no reply came for 240 seconds. timed out"


def test_a_conversation_that_is_getting_replies_keeps_the_others_going(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = Clock(monkeypatch)
    watch = stopping.FailureWatch()
    for _ in range(9):
        clock.now += 40
        watch.heard()
        watch.record(ended("failed"))
    assert watch.reason is None


def test_a_server_that_answers_but_never_gives_a_result_is_stopped_too(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = Clock(monkeypatch)
    watch = stopping.FailureWatch()
    for _ in range(10):
        clock.now += 10
        watch.heard()
        watch.record(ended("failed"))
    assert watch.reason is not None
    assert "10 conversations in a row failed" in watch.reason


async def test_conversations_that_are_still_waiting_end_as_well(
    scenario: Scenario, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(stopping, "_SILENCE_S", 0.0)

    class Hanging(FakeProvider):
        async def complete(self, *args: Any, **kwargs: Any) -> Completion:
            self.calls.append(([], None))
            if len(self.calls) > 2:
                await asyncio.sleep(3600)
            await asyncio.sleep(0.01 * len(self.calls))
            raise ProviderError(DOWN)

    async with asyncio.timeout(5):
        result = await run_simulation(scenario, Hanging(), runs_per_strategy=RUNS)

    assert statuses(result) == {"failed": 2, "aborted": 2 * RUNS - 2}
    assert all(
        run.error == result.stopped_because for run in result.runs if run.status == "aborted"
    )
