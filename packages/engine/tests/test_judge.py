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


DEAL = {
    "terms": "An 8% raise",
    "proposal_turn": 1,
    "reply": "accepted",
    "reply_turn": 2,
    "reply_quote": "Deal.",
}


@pytest.fixture
def evidence_scenario(minimal_scenario: Scenario) -> Scenario:
    """The minimal scenario, with outcomes that depend on a cited agreement."""
    fallbacks: dict[str, list[Any]] = {
        "agreed": [False],
        "raise_percent": [0],
        "deal_type": ["deferred", "refused"],
    }
    data = minimal_scenario.model_dump()
    for outcome in data["outcomes"]:
        outcome["without_agreement"] = fallbacks.get(outcome["name"])
    return Scenario.model_validate(data)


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

    assert result.analysis.objections == [f"objection {n}" for n in range(3)]


def test_schema_shape(minimal_scenario: Scenario) -> None:
    schema = judge_schema(minimal_scenario)

    assert schema["required"] == ["outcomes", "turning_point", "objections"]
    outcomes = schema["properties"]["outcomes"]
    assert outcomes["properties"]["deal_type"]["enum"] == ["raise", "deferred", "refused", None]
    assert outcomes["properties"]["notes"]["type"] == ["string", "null"]
    assert outcomes["properties"]["agreed"]["type"] == ["boolean", "null"]
    assert outcomes["properties"]["raise_percent"]["type"] == ["number", "null"]
    assert outcomes["required"] == ["agreed", "raise_percent", "deal_type", "notes"]
    assert schema["properties"]["objections"]["maxItems"] == 3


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


async def test_cited_agreement_is_kept(evidence_scenario: Scenario) -> None:
    provider = FakeProvider(sequence(reply(final_proposal=DEAL)))

    result = await judge_run(evidence_scenario, TURNS, provider)

    assert result.outcome_values["agreed"] is True
    assert result.outcome_values["raise_percent"] == 8.0
    assert result.analysis.agreement is not None
    assert result.analysis.agreement.acceptance_turn == 2


async def test_claims_without_an_agreement_fall_back(evidence_scenario: Scenario) -> None:
    provider = FakeProvider(sequence(reply(final_proposal=None)))

    result = await judge_run(evidence_scenario, TURNS[:2], provider)

    assert result.outcome_values == {
        "agreed": False,
        "raise_percent": 0.0,
        "deal_type": "deferred",
        "notes": None,
    }


async def test_allowed_value_without_agreement_is_kept(evidence_scenario: Scenario) -> None:
    outcomes = {"agreed": False, "raise_percent": 0, "deal_type": "refused", "notes": "no"}
    provider = FakeProvider(sequence(reply(final_proposal=None, outcomes=outcomes)))

    result = await judge_run(evidence_scenario, TURNS, provider)

    assert result.outcome_values["deal_type"] == "refused"


async def test_quote_match_ignores_case_spacing_and_typography(
    evidence_scenario: Scenario,
) -> None:
    turns = [*TURNS[:2], Turn(index=2, speaker="Alex", text="Great \u2013 I\u2019ll  take it!")]
    cited = {**DEAL, "reply_quote": "i'll take it"}
    provider = FakeProvider(sequence(reply(final_proposal=cited)))

    result = await judge_run(evidence_scenario, turns, provider)

    assert result.analysis.agreement is not None


@pytest.mark.parametrize("quote", ["I accept your offer", " ", None])
async def test_misquoted_acceptance_is_sent_back(
    evidence_scenario: Scenario, quote: str | None
) -> None:
    misquoted = reply(final_proposal={**DEAL, "reply_quote": quote})
    provider = FakeProvider(sequence(misquoted, reply(final_proposal=DEAL)))

    result = await judge_run(evidence_scenario, TURNS, provider)

    assert "does not appear" in provider.calls[1][0][-1]["content"]
    assert result.outcome_values["agreed"] is True


@pytest.mark.parametrize(
    "change",
    [
        {"reply": "conditional"},
        {"reply": "no_reply", "reply_turn": None, "reply_quote": None},
        {"reply_turn": 1, "reply_quote": "I can offer 8%."},
        {"reply_turn": 9},
    ],
    ids=["conditional", "no-reply", "not-after", "unspoken"],
)
async def test_unaccepted_proposal_is_no_agreement(
    evidence_scenario: Scenario, change: dict[str, Any]
) -> None:
    provider = FakeProvider(sequence(reply(final_proposal={**DEAL, **change})))

    result = await judge_run(evidence_scenario, TURNS, provider)

    assert len(provider.calls) == 1
    assert result.outcome_values["agreed"] is False
    assert result.analysis.agreement is None


async def test_two_counterparts_cannot_agree_with_each_other(evidence_scenario: Scenario) -> None:
    turns = [*TURNS[:2], Turn(index=2, speaker="Priya", text="Deal.")]
    unanswered = {**DEAL, "reply": "no_reply", "reply_turn": None, "reply_quote": None}
    provider = FakeProvider(
        sequence(reply(final_proposal=DEAL), reply(final_proposal=unanswered)),
    )

    result = await judge_run(evidence_scenario, turns, provider)

    assert "same side" in provider.calls[1][0][-1]["content"]
    assert result.outcome_values["agreed"] is False


async def test_an_approval_by_a_second_counterpart_is_traced_to_the_request(
    evidence_scenario: Scenario,
) -> None:
    turns = [
        Turn(index=0, speaker="Alex", text="I would like 8%."),
        Turn(index=1, speaker="Dana", text="I back 8%, but Priya has to sign it off."),
        Turn(index=2, speaker="Priya", text="I sign off the 8%."),
    ]
    approval = {**DEAL, "reply_quote": "I sign off the 8%."}
    provider = FakeProvider(
        sequence(
            reply(final_proposal=approval),
            reply(final_proposal={**approval, "proposal_turn": 0}),
        ),
    )

    result = await judge_run(evidence_scenario, turns, provider)

    assert result.usage.calls == 2
    assert result.outcome_values["agreed"] is True


async def test_missing_proposal_field_is_sent_back(evidence_scenario: Scenario) -> None:
    provider = FakeProvider(sequence(reply(), reply(final_proposal=DEAL)))

    result = await judge_run(evidence_scenario, TURNS, provider)

    assert len(provider.calls) == 2
    assert result.outcome_values["agreed"] is True


def test_schema_asks_for_the_proposal_before_the_outcomes(evidence_scenario: Scenario) -> None:
    schema = judge_schema(evidence_scenario)

    assert schema["required"][0] == "final_proposal"
    assert next(iter(schema["properties"])) == "final_proposal"


async def test_default_fake_responder_cites_valid_agreements(evidence_scenario: Scenario) -> None:
    results = [
        await judge_run(
            evidence_scenario,
            [*TURNS[:2], Turn(index=2, speaker="Alex", text=f"Deal {n}.")],
            FakeProvider(),
        )
        for n in range(20)
    ]

    assert all(result.usage.calls == 1 for result in results)
    assert {result.analysis.agreement is None for result in results} == {True, False}


async def test_number_outside_its_range_is_sent_back(minimal_scenario: Scenario) -> None:
    data = minimal_scenario.model_dump()
    data["outcomes"][1] |= {"min": 0, "max": 100}
    scenario = Scenario.model_validate(data)
    in_pounds = {"agreed": True, "raise_percent": 10500, "deal_type": "raise", "notes": None}
    provider = FakeProvider(sequence(reply(outcomes=in_pounds), reply()))

    result = await judge_run(scenario, TURNS, provider)

    assert "a number from 0 to 100" in provider.calls[1][0][-1]["content"]
    assert result.outcome_values["raise_percent"] == 8.0


async def test_acceptance_without_a_reply_is_sent_back(evidence_scenario: Scenario) -> None:
    uncited = {**DEAL, "reply_turn": None, "reply_quote": None}
    provider = FakeProvider(
        sequence(reply(final_proposal=uncited), reply(final_proposal=DEAL)),
    )

    result = await judge_run(evidence_scenario, TURNS, provider)

    assert result.usage.calls == 2
    assert result.analysis.agreement is not None
