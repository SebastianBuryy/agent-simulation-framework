import json
from collections.abc import Sequence
from typing import Any

import pytest
from convosim.analysis.judge import JudgeFailed, judge_run, judge_schema
from convosim.models import Scenario
from convosim.models.run import Turn
from convosim.providers.base import ChatMessage
from convosim.providers.fake import FakeProvider, Responder, default_fake_responder

TURNS = [
    Turn(index=0, speaker="Alex", text="I would like a 10% raise."),
    Turn(index=1, speaker="Dana", text="I can offer 8%."),
    Turn(index=2, speaker="Alex", text="Deal."),
]


def reply(**overrides: Any) -> str:
    payload: dict[str, Any] = {
        "outcomes": {"agreed": True, "raise_percent": 8, "deal_type": "raise", "notes": None},
        "turning_point": {"turn_index": 1, "reason": "Dana named a number."},
        "objections": ["Budget is tight"],
    }
    payload.update(overrides)
    return json.dumps(payload)


def sequence(*replies: str) -> Responder:
    queue = list(replies)

    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        return queue.pop(0) if len(queue) > 1 else queue[0]

    return respond


async def test_valid_first_try(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(sequence(reply()))

    result = await judge_run(minimal_scenario, TURNS, provider)

    assert result.outcome_values == {
        "agreed": True,
        "raise_percent": 8.0,
        "deal_type": "raise",
        "notes": None,
    }
    assert result.analysis.turning_point is not None
    assert result.analysis.turning_point.turn_index == 1
    assert result.analysis.objections == ["Budget is tight"]
    assert len(provider.calls) == 1
    assert result.usage.calls == 1


async def test_loose_values_coerced(minimal_scenario: Scenario) -> None:
    loose = {"agreed": "yes", "raise_percent": "12%", "deal_type": "Raise", "notes": "ok"}
    provider = FakeProvider(sequence(reply(outcomes=loose)))

    result = await judge_run(minimal_scenario, TURNS, provider)

    assert result.outcome_values["raise_percent"] == 12.0
    assert result.outcome_values["deal_type"] == "raise"
    assert result.outcome_values["agreed"] is True


async def test_repair_then_success(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(sequence("not json at all", reply()))

    result = await judge_run(minimal_scenario, TURNS, provider)

    assert len(provider.calls) == 2
    assert result.usage.calls == 2
    second_call_messages = provider.calls[1][0]
    assert any("Your output was invalid" in m["content"] for m in second_call_messages)
    assert second_call_messages[-2] == {"role": "assistant", "content": "not json at all"}


async def test_invalid_outcome_triggers_repair(minimal_scenario: Scenario) -> None:
    bad = reply(outcomes={"agreed": "maybe", "raise_percent": 1, "deal_type": "raise"})
    provider = FakeProvider(sequence(bad, reply()))

    await judge_run(minimal_scenario, TURNS, provider)

    assert "agreed" in provider.calls[1][0][-1]["content"]


async def test_gives_up_after_two_repairs(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(sequence("nope"))

    with pytest.raises(JudgeFailed) as caught:
        await judge_run(minimal_scenario, TURNS, provider)

    assert len(provider.calls) == 3
    assert caught.value.usage.calls == 3


async def test_out_of_range_turning_point_dropped(minimal_scenario: Scenario) -> None:
    far = {"turn_index": 99, "reason": "Nowhere"}
    provider = FakeProvider(sequence(reply(turning_point=far)))

    result = await judge_run(minimal_scenario, TURNS, provider)

    assert result.analysis.turning_point is None
    assert len(provider.calls) == 1


async def test_turning_point_ignores_system_notes(minimal_scenario: Scenario) -> None:
    turns = [*TURNS, Turn(index=3, speaker="system", text="Priya joins the conversation.")]
    at_note = {"turn_index": 3, "reason": "Priya arrived"}
    provider = FakeProvider(sequence(reply(turning_point=at_note)))

    result = await judge_run(minimal_scenario, turns, provider)

    assert result.analysis.turning_point is None


async def test_null_turning_point_allowed(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(sequence(reply(turning_point=None)))

    result = await judge_run(minimal_scenario, TURNS, provider)

    assert result.analysis.turning_point is None


async def test_objections_trimmed_and_capped(minimal_scenario: Scenario) -> None:
    objections = [f"  objection {n}  " for n in range(8)]
    provider = FakeProvider(sequence(reply(objections=objections)))

    result = await judge_run(minimal_scenario, TURNS, provider)

    assert result.analysis.objections == [f"objection {n}" for n in range(5)]


async def test_before_call_runs_per_attempt(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(sequence("nope", reply()))
    count = 0

    def tick() -> None:
        nonlocal count
        count += 1

    await judge_run(minimal_scenario, TURNS, provider, before_call=tick)

    assert count == 2


def test_schema_shape(minimal_scenario: Scenario) -> None:
    schema = judge_schema(minimal_scenario)

    assert schema["required"] == ["outcomes", "turning_point", "objections"]
    outcomes = schema["properties"]["outcomes"]
    assert outcomes["properties"]["deal_type"]["enum"] == ["raise", "deferred", "refused", None]
    assert outcomes["properties"]["notes"]["type"] == ["string", "null"]
    assert outcomes["properties"]["agreed"]["type"] == ["boolean", "null"]
    assert outcomes["properties"]["raise_percent"]["type"] == ["number", "null"]
    assert outcomes["required"] == ["agreed", "raise_percent", "deal_type", "notes"]
    assert schema["properties"]["objections"]["maxItems"] == 5


async def test_json_schema_passed_to_provider(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(sequence(reply()))

    await judge_run(minimal_scenario, TURNS, provider)

    assert provider.calls[0][1] == judge_schema(minimal_scenario)


async def test_default_fake_responder_output_is_accepted(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(default_fake_responder)

    result = await judge_run(minimal_scenario, TURNS, provider)

    assert set(result.outcome_values) == {"agreed", "raise_percent", "deal_type", "notes"}
    assert len(provider.calls) == 1


async def test_reasoning_block_before_json_is_ignored(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(sequence(f"<think>Check the numbers.</think>\n{reply()}"))

    result = await judge_run(minimal_scenario, TURNS, provider)

    assert result.outcome_values["agreed"] is True
    assert len(provider.calls) == 1
