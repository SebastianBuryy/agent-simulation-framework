"""The judge on goals that need a plain yes, where no figure is at stake."""

import json
from collections.abc import Sequence
from typing import Any

import pytest
from convosim.analysis.judge import judge_run, judge_schema
from convosim.analysis.judge_prompts import build_judge_messages
from convosim.models import OutcomeSpec, Scenario
from convosim.models.run import Turn
from convosim.providers.base import ChatMessage
from convosim.providers.fake import FakeProvider

TURNS = [
    Turn(index=0, speaker="Alex", text="Could I have until Monday?"),
    Turn(index=1, speaker="Dana", text="I will grant you until Monday, but use it well."),
    Turn(index=2, speaker="Alex", text="Thank you, I will."),
]
YES = {"turn": 1, "quote": "I will grant you until Monday"}
MISQUOTED = {"turn": 1, "quote": "Take all the time you need"}
OWN_WORDS = {"turn": 2, "quote": "Thank you, I will."}


@pytest.fixture
def request_scenario(minimal_scenario: Scenario) -> Scenario:
    outcomes = [
        OutcomeSpec(
            name="granted",
            description="True if Dana granted the extension.",
            type="boolean",
            without_agreement=[False],
        ),
        OutcomeSpec(
            name="ending",
            description="How it ended.",
            type="category",
            categories=["extended", "open", "refused"],
            without_agreement=["open", "refused"],
        ),
    ]
    return Scenario.model_validate(
        {**minimal_scenario.model_dump(), "outcomes": [o.model_dump() for o in outcomes]}
        | {"success_rule": {"all_of": [{"outcome": "granted", "op": "==", "value": True}]}}
    )


def judge_reply(*, granted: bool = True, ending: str = "extended", **evidence: Any) -> str:
    return json.dumps(
        {
            **evidence,
            "outcomes": {"granted": granted, "ending": ending},
            "turning_point": None,
            "objections": [],
        }
    )


def provider_with(*replies: str) -> FakeProvider:
    queue = list(replies)

    def respond(_: Sequence[ChatMessage], __: str | None, ___: dict[str, Any] | None) -> str:
        return queue.pop(0)

    return FakeProvider(respond)


async def test_a_granted_request_is_an_agreement(request_scenario: Scenario) -> None:
    provider = provider_with(judge_reply(last_answer=YES))

    result = await judge_run(request_scenario, TURNS, provider)

    assert result.outcome_values == {"granted": True, "ending": "extended"}
    agreement = result.analysis.agreement
    assert agreement is not None
    assert (agreement.acceptance_turn, agreement.acceptance_quote) == (1, YES["quote"])
    assert agreement.terms is None


@pytest.mark.parametrize(
    "evidence",
    [{"last_answer": MISQUOTED}, {"last_answer": OWN_WORDS}, {"last_answer": None}, {}],
    ids=["misquoted", "own-side", "null", "missing"],
)
async def test_a_yes_without_proof_is_sent_back(
    request_scenario: Scenario, evidence: dict[str, Any]
) -> None:
    provider = provider_with(judge_reply(**evidence), judge_reply(last_answer=YES))

    result = await judge_run(request_scenario, TURNS, provider)

    assert len(provider.calls) == 2
    assert result.outcome_values["granted"] is True


async def test_a_no_needs_no_proof(request_scenario: Scenario) -> None:
    provider = provider_with(judge_reply(granted=False, ending="refused", last_answer=MISQUOTED))

    result = await judge_run(request_scenario, TURNS, provider)

    assert result.outcome_values == {"granted": False, "ending": "refused"}
    assert result.analysis.agreement is None


async def test_the_other_outcomes_cannot_contradict_a_no(request_scenario: Scenario) -> None:
    provider = provider_with(judge_reply(granted=False, ending="extended", last_answer=YES))

    result = await judge_run(request_scenario, TURNS, provider)

    assert result.outcome_values == {"granted": False, "ending": "open"}


def test_the_judge_cites_an_answer_and_no_proposal(request_scenario: Scenario) -> None:
    schema = judge_schema(request_scenario)
    prompt = build_judge_messages(request_scenario, TURNS)[0]["content"]

    assert schema["required"][0] == next(iter(schema["properties"])) == "last_answer"
    assert schema["properties"]["last_answer"]["type"] == "object"
    assert "last_answer" in prompt
    assert "final_proposal" not in json.dumps(schema) + prompt
