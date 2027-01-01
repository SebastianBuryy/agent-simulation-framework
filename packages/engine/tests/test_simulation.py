import asyncio
import json
import logging
from collections import defaultdict
from collections.abc import Sequence
from typing import Any

import pytest
from convosim.analysis.advice import Advice
from convosim.analysis.advice import max_calls as max_advice_calls
from convosim.models import Limits, Scenario, Strategy
from convosim.providers.base import ChatMessage, Completion, ProviderConfig, ProviderError
from convosim.providers.fake import FAKE_CONFIG, FakeProvider, default_fake_responder
from convosim.scenario_io import resolve_parameters
from convosim.simulation import (
    Budget,
    BudgetExceeded,
    RunFinished,
    RunStarted,
    SimulationEvent,
    SimulationFinished,
    TurnEvent,
    _plan_runs,
    default_budget,
    keep_played,
    run_simulation,
)

HOSTED_CONFIG = ProviderConfig(name="fake-hosted", kind="hosted", base_url="fake://", model="fake")


@pytest.fixture
def resolved(minimal_scenario: Scenario) -> Scenario:
    return resolve_parameters(minimal_scenario, {})


def judge_reply(objections: Sequence[str] = (), **outcomes: Any) -> str:
    return json.dumps(
        {
            "outcomes": {
                "agreed": True,
                "raise_percent": 12,
                "deal_type": "raise",
                "notes": "ok",
                **outcomes,
            },
            "turning_point": None,
            "objections": list(objections),
        }
    )


def single_strategy(scenario: Scenario) -> Scenario:
    return scenario.model_copy(update={"strategies": scenario.strategies[:1]})


async def test_runs_all_strategies(resolved: Scenario) -> None:
    result = await run_simulation(resolved, FakeProvider(), runs_per_strategy=3, judge_model=None)

    assert len(result.runs) == 6
    assert len(result.report.strategies) == 2
    assert all(run.status == "completed" for run in result.runs)
    assert [run.id for run in result.runs[:3]] == ["direct-000", "direct-001", "direct-002"]
    assert result.runs[3].id == "soft-000"


@pytest.mark.parametrize("config", [FAKE_CONFIG, HOSTED_CONFIG])
@pytest.mark.parametrize("count", [0, 101])
async def test_cap_enforced(resolved: Scenario, config: ProviderConfig, count: int) -> None:
    with pytest.raises(ValueError, match="between 1 and 100"):
        await run_simulation(resolved, FakeProvider(config=config), runs_per_strategy=count)


async def test_cap_allows_100(resolved: Scenario) -> None:
    result = await run_simulation(single_strategy(resolved), FakeProvider(), runs_per_strategy=100)

    assert len(result.runs) == 100


async def test_only_missing_runs_are_played(resolved: Scenario) -> None:
    first = await run_simulation(resolved, FakeProvider(), runs_per_strategy=2)
    started: list[str] = []

    async def on_event(event: SimulationEvent) -> None:
        if isinstance(event, RunStarted):
            started.append(event.run_id)

    more = await run_simulation(
        resolved, FakeProvider(), runs_per_strategy=3, earlier=first.runs, on_event=on_event
    )

    assert sorted(started) == ["direct-002", "soft-002"]
    assert [run for run in more.runs if run.id not in started] == first.runs
    assert [strategy.runs_scored for strategy in more.report.strategies] == [3, 3]
    assert [run.seed for run in more.runs] == [0, 1, 2, 0, 1, 2]


async def test_a_gap_in_the_earlier_runs_is_filled(resolved: Scenario) -> None:
    first = await run_simulation(resolved, FakeProvider(), runs_per_strategy=2)

    more = await run_simulation(
        resolved, FakeProvider(), runs_per_strategy=2, earlier=first.runs[1:]
    )

    assert [run.id for run in more.runs] == [run.id for run in first.runs]


async def test_only_runs_without_a_technical_failure_are_kept(resolved: Scenario) -> None:
    runs = (await run_simulation(resolved, FakeProvider(), runs_per_strategy=2)).runs
    runs[0].status = "failed"
    runs[1].status = "aborted"
    # The judge's failure is a result of the conversation. Repeating it would pick the easy ones.
    runs[2].status = "extraction_failed"

    assert keep_played(runs) == runs[2:]


async def test_budget_aborts_remaining(resolved: Scenario) -> None:
    budget = Budget(max_calls=10)
    result = await run_simulation(resolved, FakeProvider(), runs_per_strategy=3, budget=budget)

    assert any(run.status == "aborted" for run in result.runs)
    assert budget.calls <= 10
    assert len(result.runs) == 6


async def test_cost_cap_aborts(resolved: Scenario) -> None:
    config = FAKE_CONFIG.model_copy(update={"input_usd_per_mtok": 1_000_000.0})
    budget = Budget(max_calls=1_000, max_cost_usd=50.0)
    result = await run_simulation(
        resolved, FakeProvider(config=config), runs_per_strategy=3, budget=budget
    )

    assert any(run.status == "aborted" for run in result.runs)
    assert budget.cost_usd >= 50.0


async def test_provider_error_marks_failed(resolved: Scenario) -> None:
    raised = False

    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        nonlocal raised
        if not raised:
            raised = True
            raise ProviderError("boom")
        return default_fake_responder(messages, model, json_schema)

    result = await run_simulation(resolved, FakeProvider(respond), runs_per_strategy=2)

    failed = [run for run in result.runs if run.status == "failed"]
    assert len(failed) == 1
    assert failed[0].error == "boom"
    assert sum(run.status == "completed" for run in result.runs) == 3


async def test_unexpected_exception_marks_failed(resolved: Scenario) -> None:
    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        raise KeyError("surprise")

    result = await run_simulation(
        single_strategy(resolved), FakeProvider(respond), runs_per_strategy=2
    )

    assert [run.status for run in result.runs] == ["failed", "failed"]
    assert all(run.error for run in result.runs)


async def test_empty_conversation_failed_without_judge(resolved: Scenario) -> None:
    provider = FakeProvider(lambda messages, model, json_schema: "")
    result = await run_simulation(single_strategy(resolved), provider, runs_per_strategy=2)

    assert all(run.status == "failed" for run in result.runs)
    assert all(run.error == "empty conversation" for run in result.runs)
    assert all(schema is None for _, schema in provider.calls)


async def test_judge_failure_marks_extraction_failed(resolved: Scenario) -> None:
    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        if json_schema is not None:
            return "not json"
        return default_fake_responder(messages, model, json_schema)

    result = await run_simulation(
        single_strategy(resolved), FakeProvider(respond), runs_per_strategy=2
    )

    assert all(run.status == "extraction_failed" for run in result.runs)
    assert all(run.error for run in result.runs)
    assert all(run.turns for run in result.runs)
    judge_calls = 3
    assert all(run.usage.calls > judge_calls for run in result.runs)


async def test_events_order_per_run(resolved: Scenario) -> None:
    events: list[SimulationEvent] = []

    async def collect(event: SimulationEvent) -> None:
        events.append(event)

    result = await run_simulation(resolved, FakeProvider(), runs_per_strategy=2, on_event=collect)

    positions: dict[str, list[str]] = defaultdict(list)
    for event in events:
        if isinstance(event, RunStarted | TurnEvent):
            positions[event.run_id].append(event.type)
        elif isinstance(event, RunFinished):
            positions[event.run.id].append(event.type)
    assert len(positions) == len(result.runs)
    for kinds in positions.values():
        assert kinds[0] == "run_started"
        assert kinds[-1] == "run_finished"
        assert set(kinds[1:-1]) == {"turn"}
    finished = [event for event in events if isinstance(event, SimulationFinished)]
    assert len(finished) == 1
    assert events[-1] is finished[0]


async def test_success_computed_from_rule(resolved: Scenario) -> None:
    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        if json_schema is not None:
            return judge_reply()
        return default_fake_responder(messages, model, json_schema)

    result = await run_simulation(resolved, FakeProvider(respond), runs_per_strategy=2)
    assert all(run.success is True for run in result.runs)

    def stingy(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        if json_schema is not None:
            return judge_reply(raise_percent=5)
        return default_fake_responder(messages, model, json_schema)

    result = await run_simulation(resolved, FakeProvider(stingy), runs_per_strategy=2)
    assert all(run.success is False for run in result.runs)


async def test_every_strategy_gets_the_same_seeds(resolved: Scenario) -> None:
    first = await run_simulation(resolved, FakeProvider(), runs_per_strategy=3, base_seed=7)
    second = await run_simulation(resolved, FakeProvider(), runs_per_strategy=3, base_seed=7)

    assert [run.seed for run in first.runs] == [7, 8, 9, 7, 8, 9]
    assert [run.turns for run in first.runs] == [run.turns for run in second.runs]


class CountingProvider(FakeProvider):
    """Remembers every completion it gave, including those for the report."""

    async def complete(self, *args: Any, **kwargs: Any) -> Completion:
        completion = await super().complete(*args, **kwargs)
        self.given = [*getattr(self, "given", []), completion]
        return completion


async def test_cost_is_computed_from_provider_pricing(resolved: Scenario) -> None:
    config = FAKE_CONFIG.model_copy(update={"input_usd_per_mtok": 1.0, "output_usd_per_mtok": 2.0})
    budget = Budget(max_calls=1_000)
    provider = CountingProvider(config=config)
    result = await run_simulation(
        single_strategy(resolved), provider, runs_per_strategy=2, budget=budget
    )

    for run in result.runs:
        expected = config.cost(run.usage.input_tokens, run.usage.output_tokens)
        assert run.usage.cost_usd == pytest.approx(expected)
        assert run.usage.cost_usd > 0
    # The report makes calls of its own, which belong to no conversation.
    every_call = sum(config.cost(c.input_tokens, c.output_tokens) for c in provider.given)
    assert budget.cost_usd == pytest.approx(every_call)


def test_budget_limits() -> None:
    budget = Budget(max_calls=2)
    budget.charge_call()
    budget.charge_call()
    with pytest.raises(BudgetExceeded):
        budget.charge_call()
    assert budget.calls == 2

    capped = Budget(max_calls=10, max_cost_usd=1.0)
    capped.add_cost(1.0)
    with pytest.raises(BudgetExceeded):
        capped.charge_call()


def test_default_budget_scales_with_runs(resolved: Scenario) -> None:
    budget = default_budget(resolved, new_runs=4)
    for _ in range(4 * (resolved.limits.max_turns + 3) + 3 + max_advice_calls()):
        budget.charge_call()
    with pytest.raises(BudgetExceeded):
        budget.charge_call()


def test_default_budget_lets_people_resist_until_the_last_message(resolved: Scenario) -> None:
    """Someone with a reason takes two calls per message, one to read and one to answer."""
    against = resolved.counterparts[0].model_copy(update={"reason": "There is no money."})
    scenario = resolved.model_copy(update={"counterparts": [against, *resolved.counterparts[1:]]})
    budget = default_budget(scenario, new_runs=4)
    for _ in range(4 * (2 * scenario.limits.max_turns + 3) + 3 + max_advice_calls()):
        budget.charge_call()
    with pytest.raises(BudgetExceeded):
        budget.charge_call()


def test_default_budget_accepts_a_cost_cap(resolved: Scenario) -> None:
    budget = default_budget(resolved, new_runs=1, max_cost_usd=0.5)
    budget.add_cost(0.5)
    with pytest.raises(BudgetExceeded, match="cost budget"):
        budget.charge_call()


async def test_raising_handler_does_not_affect_runs(
    resolved: Scenario, caplog: pytest.LogCaptureFixture
) -> None:
    async def explode(event: SimulationEvent) -> None:
        raise RuntimeError("handler broke")

    with caplog.at_level(logging.ERROR, logger="convosim.simulation"):
        result = await run_simulation(
            resolved, FakeProvider(), runs_per_strategy=2, on_event=explode
        )

    assert len(result.runs) == 4
    assert all(run.status == "completed" for run in result.runs)
    messages = [record.getMessage() for record in caplog.records]
    assert any("simulation_finished" in message for message in messages)
    assert any("run_started" in message for message in messages)


async def test_aborted_run_keeps_the_usage_of_its_completed_calls(resolved: Scenario) -> None:
    budget = Budget(max_calls=2)
    result = await run_simulation(
        single_strategy(resolved), FakeProvider(), runs_per_strategy=1, budget=budget
    )

    (run,) = result.runs
    assert run.status == "aborted"
    assert run.usage.calls == 2
    assert run.usage.input_tokens > 0


async def test_cost_cap_stops_new_calls_within_a_conversation(resolved: Scenario) -> None:
    config = FAKE_CONFIG.model_copy(update={"input_usd_per_mtok": 1_000_000.0})
    budget = Budget(max_calls=1_000, max_cost_usd=1.0)
    result = await run_simulation(
        single_strategy(resolved),
        FakeProvider(config=config),
        runs_per_strategy=1,
        budget=budget,
    )

    (run,) = result.runs
    assert run.status == "aborted"
    assert run.usage.calls == 1
    assert run.usage.cost_usd == pytest.approx(budget.cost_usd)


async def test_failed_judge_usage_is_counted_once(resolved: Scenario) -> None:
    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        return "not json" if json_schema is not None else "Fine. [CONVERSATION OVER]"

    provider = FakeProvider(respond)
    result = await run_simulation(
        single_strategy(resolved), provider, runs_per_strategy=1, budget=Budget(max_calls=100)
    )

    (run,) = result.runs
    assert run.status == "extraction_failed"
    assert run.usage.calls == len(provider.calls)


async def test_unresolved_parameters_are_rejected(minimal_scenario: Scenario) -> None:
    with pytest.raises(ValueError, match="must be resolved with resolve_parameters"):
        await run_simulation(minimal_scenario, FakeProvider(), runs_per_strategy=1)


async def test_leftover_placeholder_is_rejected(resolved: Scenario) -> None:
    broken = resolved.model_copy(update={"situation": "Alex asks for {{ target }} more."})
    with pytest.raises(ValueError, match="must be resolved with resolve_parameters"):
        await run_simulation(broken, FakeProvider(), runs_per_strategy=1)


def test_run_ids_stay_unique_when_strategy_slugs_collide(resolved: Scenario) -> None:
    strategies = [
        Strategy(name="Hard sell", instructions="Push."),
        Strategy(name="hard-sell!", instructions="Push gently."),
        Strategy(name="!!!", instructions="Say nothing."),
    ]
    scenario = resolved.model_copy(update={"strategies": strategies})

    ids = [plan.id for plan in _plan_runs(scenario, 2, base_seed=0)]

    assert ids == [
        "hard-sell-000",
        "hard-sell-001",
        "s1-000",
        "s1-001",
        "s2-000",
        "s2-001",
    ]


async def test_unexpected_exception_is_logged_with_traceback(
    resolved: Scenario, caplog: pytest.LogCaptureFixture
) -> None:
    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        raise KeyError("surprise")

    with caplog.at_level(logging.ERROR, logger="convosim.simulation"):
        await run_simulation(single_strategy(resolved), FakeProvider(respond), runs_per_strategy=1)

    assert any(record.exc_info for record in caplog.records)


async def test_runs_record_whether_they_ended_naturally(resolved: Scenario) -> None:
    result = await run_simulation(resolved, FakeProvider(), runs_per_strategy=1)
    assert all(run.ended_naturally is True for run in result.runs)

    short = resolved.model_copy(update={"limits": Limits(max_turns=2)})
    result = await run_simulation(short, FakeProvider(), runs_per_strategy=1)
    assert all(run.ended_naturally is False for run in result.runs)


async def test_conversations_start_in_turn_and_only_as_many_as_fit(resolved: Scenario) -> None:
    started: list[str] = []
    playing = 0
    most = 0

    async def watch(event: SimulationEvent) -> None:
        nonlocal playing, most
        await asyncio.sleep(0)
        if event.type == "run_started":
            started.append(event.strategy)
            playing += 1
            most = max(most, playing)
        elif event.type == "run_finished":
            playing -= 1

    await run_simulation(resolved, FakeProvider(), runs_per_strategy=3, on_event=watch)

    assert most == FAKE_CONFIG.concurrency
    assert started == ["direct", "soft"] * 3


def reach_the_goal(
    messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
) -> str:
    if json_schema and "outcomes" in json_schema["properties"]:
        return judge_reply(objections=["Too expensive"])
    return default_fake_responder(messages, model, json_schema)


async def test_a_finished_simulation_ends_in_a_plan(resolved: Scenario) -> None:
    result = await run_simulation(resolved, FakeProvider(reach_the_goal), runs_per_strategy=2)

    plan = result.report.plan
    assert plan is not None
    assert plan.openings
    [answer] = plan.answers
    assert answer.concern == "Too expensive"
    assert answer.exchange is not None
    assert result.advice == Advice(answers=[answer], request=plan.request)


async def test_a_plan_step_that_breaks_costs_only_the_advice(resolved: Scenario) -> None:
    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        if json_schema and "exchange" in json_schema["properties"]:
            raise AttributeError("'str' object has no attribute 'choices'")
        return reach_the_goal(messages, model, json_schema)

    result = await run_simulation(resolved, FakeProvider(respond), runs_per_strategy=2)

    assert result.report.objection_themes
    assert result.report.plan is not None
    assert result.report.plan.openings
    assert result.report.plan.answers == []
