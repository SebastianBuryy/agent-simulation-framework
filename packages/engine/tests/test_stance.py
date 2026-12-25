"""People who make up their mind before they speak."""

import json
from collections.abc import Sequence
from typing import Any

import pytest
from convosim.conversation.loop import run_conversation
from convosim.conversation.stance import Stance, stance_instructions
from convosim.models import Scenario
from convosim.models.traits import TraitRange
from convosim.providers.base import ChatMessage, ProviderError
from convosim.providers.fake import FakeProvider


def stance(message: str) -> str:
    return Stance(
        best_point="two jobs since May",
        reason_answered=False,
        worry_answered=False,
        answer="no",
        message=message,
    ).model_dump_json()


def with_dana(scenario: Scenario, *, openness: int = 3, max_turns: int = 2) -> Scenario:
    """Alex and a Dana who decides before she speaks."""
    dana = scenario.counterparts[0].model_copy(
        update={
            "decides_first": True,
            "traits": {"openness": TraitRange(low=openness, high=openness)},
        }
    )
    limits = scenario.limits.model_copy(update={"max_turns": max_turns})
    return scenario.model_copy(update={"counterparts": [dana], "limits": limits})


def answering(*replies: str) -> FakeProvider:
    """Gives these replies, in order, to whoever is asked for a stance."""
    left = list(replies)

    def respond(_: Sequence[ChatMessage], __: str | None, schema: dict[str, Any] | None) -> str:
        return left.pop(0) if schema else "Can I have a raise?"

    return FakeProvider(respond)


async def test_only_the_message_is_said(minimal_scenario: Scenario) -> None:
    provider = answering(stance("There is no budget."))
    scenario = with_dana(minimal_scenario)
    result = await run_conversation(scenario, scenario.strategies[0], provider, seed=1)
    assert [turn.text for turn in result.turns] == ["Can I have a raise?", "There is no budget."]
    assert [schema is not None for _, schema in provider.calls] == [False, True]


async def test_nobody_else_sees_what_someone_decided(minimal_scenario: Scenario) -> None:
    provider = answering(stance("Let me think."))
    scenario = with_dana(minimal_scenario, max_turns=3)
    await run_conversation(scenario, scenario.strategies[0], provider, seed=1)
    assert "two jobs since May" not in json.dumps(provider.calls[-1][0])


async def test_an_unusable_stance_is_asked_for_again_and_paid_for(
    minimal_scenario: Scenario,
) -> None:
    provider = answering("{}", stance("No."))
    scenario = with_dana(minimal_scenario)
    result = await run_conversation(scenario, scenario.strategies[0], provider, seed=1)
    assert result.turns[-1].text == "No."
    assert result.usage.calls == 3


async def test_someone_who_never_decides_ends_the_run(minimal_scenario: Scenario) -> None:
    provider = answering("{}", "{}", "{}")
    scenario = with_dana(minimal_scenario)
    with pytest.raises(ProviderError):
        await run_conversation(scenario, scenario.strategies[0], provider, seed=1)
    assert len(provider.calls) == 1 + 3


async def test_stubborn_people_need_more_before_they_say_yes(minimal_scenario: Scenario) -> None:
    asked: list[str] = []
    for openness in (1, 5):
        provider = answering(stance("No."))
        scenario = with_dana(minimal_scenario, openness=openness)
        await run_conversation(scenario, scenario.strategies[0], provider, seed=1)
        asked.append(provider.calls[-1][0][0]["content"])
    assert "yes only if both are true" in asked[0]
    assert "or if one is true" in asked[1]


@pytest.mark.parametrize("openness", [None, 1, 2, 3, 4, 5])
def test_every_character_is_told_what_a_yes_takes(openness: int | None) -> None:
    assert "- answer: yes" in stance_instructions(openness)
