"""Outcomes that hold only if certain people said so themselves."""

import json
from typing import Any

import pytest
from convosim.analysis.judge import JudgeFailed, judge_run, judge_schema
from convosim.analysis.judge_prompts import build_judge_messages
from convosim.models import OutcomeSpec, Scenario
from convosim.models.run import Turn
from convosim.providers.fake import FakeProvider
from pydantic import ValidationError

TURNS = [
    Turn(index=0, speaker="Alex", text="Can we split the cost three ways?"),
    Turn(index=1, speaker="Dana", text="Yes, I will pay a third."),
    Turn(index=2, speaker="Priya", text="I need to look at my budget first."),
    Turn(index=3, speaker="Alex", text="Please do."),
]
DANA = {"turn": 1, "quote": "Yes, I will pay a third", "shows_it": True}
PRIYA_WAITS = {"turn": 2, "quote": "I need to look at my budget first", "shows_it": False}
PRIYA_AGREES = PRIYA_WAITS | {"shows_it": True}


@pytest.fixture
def group_scenario(minimal_scenario: Scenario) -> Scenario:
    raw = minimal_scenario.model_dump()
    dana = raw["counterparts"][0] | {"name": "Dana"}
    shared = OutcomeSpec(
        name="shared",
        description="True if Dana and Priya agreed to pay a third each.",
        type="boolean",
        without_agreement=[False],
        said_by=["Dana", "Priya"],
    )
    return Scenario.model_validate(
        raw
        | {
            "counterparts": [dana, dana | {"name": "Priya"}],
            "outcomes": [shared.model_dump()],
            "success_rule": {"all_of": [{"outcome": "shared", "op": "==", "value": True}]},
        }
    )


def reply(statements: dict[str, Any] | None, *, shared: bool = True) -> str:
    evidence = {} if statements is None else {"statements": {"shared": statements}}
    return json.dumps(
        {
            "last_answer": {"turn": 1, "quote": "Yes, I will pay a third"},
            **evidence,
            "outcomes": {"shared": shared},
            "turning_point": None,
            "objections": [],
        }
    )


def provider_with(*replies: str) -> FakeProvider:
    queue = list(replies)
    return FakeProvider(lambda *_: queue.pop(0))


async def test_one_yes_does_not_count_for_everyone(group_scenario: Scenario) -> None:
    provider = provider_with(reply({"Dana": DANA, "Priya": PRIYA_WAITS}))

    result = await judge_run(group_scenario, TURNS, provider)

    assert result.outcome_values == {"shared": False}
    assert result.analysis.agreement is None


async def test_it_holds_once_everyone_said_so(group_scenario: Scenario) -> None:
    provider = provider_with(reply({"Dana": DANA, "Priya": PRIYA_AGREES}))

    result = await judge_run(group_scenario, TURNS, provider)

    assert result.outcome_values == {"shared": True}
    assert result.analysis.agreement is not None


async def test_a_no_stays_a_no_whatever_people_said(group_scenario: Scenario) -> None:
    provider = provider_with(reply({"Dana": DANA, "Priya": PRIYA_AGREES}, shared=False))

    assert (await judge_run(group_scenario, TURNS, provider)).outcome_values == {"shared": False}


@pytest.mark.parametrize(
    "priya",
    [
        DANA,
        PRIYA_AGREES | {"quote": "I will pay too"},
        PRIYA_AGREES | {"turn": 9},
    ],
    ids=["someone-else", "misquoted", "no-such-message"],
)
async def test_words_that_person_never_said_are_sent_back(
    group_scenario: Scenario, priya: dict[str, Any]
) -> None:
    right = reply({"Dana": DANA, "Priya": PRIYA_WAITS})
    provider = provider_with(reply({"Dana": DANA, "Priya": priya}), right)

    result = await judge_run(group_scenario, TURNS, provider)

    assert result.outcome_values == {"shared": False}
    assert "Priya" in provider.calls[1][0][-1]["content"]


@pytest.mark.parametrize("statements", [None, {"Dana": DANA}], ids=["none", "one-missing"])
async def test_a_yes_without_everyones_words_is_never_accepted(
    group_scenario: Scenario, statements: dict[str, Any] | None
) -> None:
    provider = provider_with(*[reply(statements)] * 3)
    with pytest.raises(JudgeFailed, match="cite a message by"):
        await judge_run(group_scenario, TURNS, provider)


async def test_someone_who_never_spoke_did_not_say_it(group_scenario: Scenario) -> None:
    provider = provider_with(reply({"Dana": DANA}))

    result = await judge_run(group_scenario, [*TURNS[:2], TURNS[3]], provider)

    assert result.outcome_values == {"shared": False}


def test_the_judge_quotes_people_before_its_verdict(group_scenario: Scenario) -> None:
    schema = judge_schema(group_scenario, TURNS)
    fields = list(schema["properties"])
    people = schema["properties"]["statements"]["properties"]["shared"]

    assert fields.index("statements") < fields.index("outcomes")
    assert "statements" in schema["required"]
    assert people["required"] == ["Dana", "Priya"]
    assert "shared: Dana, Priya" in build_judge_messages(group_scenario, TURNS)[0]["content"]


def test_only_peoples_own_messages_can_be_cited(group_scenario: Scenario) -> None:
    turns = [*TURNS, Turn(index=4, speaker="Dana", text="Good.")]
    people = judge_schema(group_scenario, turns)["properties"]["statements"]["properties"]
    cited = {name: s["properties"]["turn"] for name, s in people["shared"]["properties"].items()}
    assert cited == {
        "Dana": {"type": "integer", "enum": [1, 4]},
        "Priya": {"type": "integer", "enum": [2]},
    }


def test_someone_who_never_spoke_is_not_asked_for(group_scenario: Scenario) -> None:
    schema = judge_schema(group_scenario, TURNS[:2])
    assert schema["properties"]["statements"]["properties"]["shared"]["required"] == ["Dana"]
    assert "statements" not in judge_schema(group_scenario, TURNS[:1])["properties"]


def test_other_scenarios_are_judged_as_before(minimal_scenario: Scenario) -> None:
    assert "statements" not in judge_schema(minimal_scenario, TURNS)["properties"]
    assert "statements" not in build_judge_messages(minimal_scenario, TURNS)[0]["content"]


def test_a_person_who_is_no_longer_in_the_scenario_is_not_asked_for(
    group_scenario: Scenario,
) -> None:
    raw = group_scenario.model_dump()
    raw["counterparts"].pop()
    schema = judge_schema(Scenario.model_validate(raw), TURNS)
    assert schema["properties"]["statements"]["properties"]["shared"]["required"] == ["Dana"]


def test_only_a_yes_or_no_can_need_peoples_words() -> None:
    with pytest.raises(ValidationError, match="said_by"):
        OutcomeSpec(name="raise", description="The raise.", type="number", said_by=["Dana"])


async def test_the_scripted_provider_quotes_everyone(group_scenario: Scenario) -> None:
    result = await judge_run(group_scenario, TURNS, FakeProvider())
    assert result.usage.calls == 1
