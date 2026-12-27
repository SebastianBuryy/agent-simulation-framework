"""People with a reason against it: what they are asked, told and say."""

import json
from collections.abc import Sequence
from typing import Any

import pytest
from convosim.conversation.belief import Reading
from convosim.conversation.loop import ConversationResult, run_conversation
from convosim.models import Scenario
from convosim.providers.base import ChatMessage, ProviderError
from convosim.providers.fake import FakeProvider


def reading(**answers: bool) -> str:
    return json.dumps(dict.fromkeys(Reading.model_fields, False) | answers)


def with_dana(scenario: Scenario, *, max_turns: int = 20, **fields: Any) -> Scenario:
    """Alex and a Dana who has something against it."""
    against = {"reason": "There is no budget.", "worry": "Others will ask as well.", "traits": {}}
    dana = scenario.counterparts[0].model_copy(update=against | fields)
    limits = scenario.limits.model_copy(update={"max_turns": max_turns})
    return scenario.model_copy(update={"counterparts": [dana], "limits": limits})


def answering(*readings: str) -> FakeProvider:
    """Reads messages as told, in order, and says the same thing whoever speaks."""
    left = list(readings)

    def respond(_: Sequence[ChatMessage], __: str | None, schema: dict[str, Any] | None) -> str:
        return (left.pop(0) if left else reading()) if schema else "I see."

    return FakeProvider(respond)


def told(provider: FakeProvider) -> list[str]:
    """What Dana was asked before each of her messages."""
    spoken = [m[-1]["content"] for m, schema in provider.calls if not schema]
    return [text for text in spoken if "Write Dana's next message" in text]


async def play(scenario: Scenario, provider: FakeProvider) -> ConversationResult:
    return await run_conversation(scenario, scenario.strategies[0], provider, seed=1)


async def test_people_are_told_what_was_decided_last(minimal_scenario: Scenario) -> None:
    provider = answering(
        reading(asks_what_is_wrong=True),
        reading(answers_reason=True, understands_reason=True),
        reading(answers_worry=True, understands_worry=True),
    )
    await play(with_dana(minimal_scenario, max_turns=12), provider)
    first, second, third, *_ = told(provider)
    assert first.endswith("Others will ask as well.")
    assert "agree to nothing" in second
    assert "In this message you agree" in third


async def test_the_reason_is_only_given_once(minimal_scenario: Scenario) -> None:
    """Told to give it each time, people said the same sentence five times in a row."""
    provider = answering()
    await play(with_dana(minimal_scenario, max_turns=12), provider)
    first, second, *_ = told(provider)
    assert "give your reason: There is no budget." in first
    assert "do not say it again" in second


async def test_someone_who_leaves_says_goodbye_once(minimal_scenario: Scenario) -> None:
    provider = answering()
    await play(with_dana(minimal_scenario), provider)
    goodbye, short = told(provider)[-2:]
    assert "say goodbye" in goodbye
    assert "one short sentence" in short


async def test_the_reading_sees_the_reason_the_worry_and_the_new_message(
    minimal_scenario: Scenario,
) -> None:
    provider = answering()
    await play(with_dana(minimal_scenario, max_turns=2), provider)
    system, user = next(m for m, schema in provider.calls if schema)
    assert "There is no budget." in system["content"]
    assert "Others will ask as well." in system["content"]
    assert user["content"].endswith("New message:\nAlex: I see.")


async def test_the_other_side_never_sees_the_worry(minimal_scenario: Scenario) -> None:
    provider = answering()
    await play(with_dana(minimal_scenario, max_turns=6), provider)
    for messages, schema in provider.calls:
        if not schema and "Write Alex's next message" in messages[-1]["content"]:
            assert "Others will ask as well." not in json.dumps(messages)


async def test_the_talk_ends_when_nothing_new_comes(minimal_scenario: Scenario) -> None:
    result = await play(with_dana(minimal_scenario), answering())
    assert result.ended_naturally
    assert len(result.turns) < 14


async def test_a_yes_needs_no_more_reading(minimal_scenario: Scenario) -> None:
    convincing = reading(
        understands_reason=True, answers_reason=True, understands_worry=True, answers_worry=True
    )
    provider = answering(convincing, convincing)
    await play(with_dana(minimal_scenario, max_turns=10), provider)
    assert sum(schema is not None for _, schema in provider.calls) == 2


async def test_your_approach_is_done_once_they_have_agreed(minimal_scenario: Scenario) -> None:
    convincing = reading(
        understands_reason=True, answers_reason=True, understands_worry=True, answers_worry=True
    )
    provider = answering(convincing, convincing)
    scenario = with_dana(minimal_scenario, max_turns=8)
    await play(scenario, provider)

    spoken = [m[-1]["content"] for m, schema in provider.calls if not schema]
    first, second, *later = [text for text in spoken if "Write Alex's next message" in text]
    approach = scenario.strategies[0].instructions
    assert approach in first and approach in second
    assert later and all(approach not in text for text in later)
    assert all("have agreed" in text for text in later)


async def test_a_reading_that_never_fits_ends_the_run(minimal_scenario: Scenario) -> None:
    provider = answering("{}", "{}", "{}")
    with pytest.raises(ProviderError):
        await play(with_dana(minimal_scenario), provider)
    assert len(provider.calls) == 1 + 3


async def test_people_without_a_reason_just_talk(minimal_scenario: Scenario) -> None:
    provider = answering()
    await play(with_dana(minimal_scenario, max_turns=4, reason=" ", worry=""), provider)
    assert all(schema is None for _, schema in provider.calls)
