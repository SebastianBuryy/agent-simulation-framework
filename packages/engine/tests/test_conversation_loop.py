import re
from collections import defaultdict
from collections.abc import Sequence
from typing import Any

from convosim.conversation.loop import run_conversation
from convosim.models import Scenario
from convosim.models.run import Turn
from convosim.providers.base import ChatMessage
from convosim.providers.fake import FakeProvider, Responder

NEXT_MESSAGE = re.compile(r"Write (.+?)'s next message")


def scripted(replies: dict[str, list[str]], default: str = "Fine.") -> Responder:
    """Builds a responder that plays each speaker's replies in order."""
    cursors: dict[str, int] = defaultdict(int)

    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        match = NEXT_MESSAGE.search(messages[-1]["content"])
        assert match is not None
        name = match.group(1)
        script = replies.get(name, [])
        index = cursors[name]
        cursors[name] += 1
        return script[index] if index < len(script) else default

    return respond


def with_limit(scenario: Scenario, max_turns: int) -> Scenario:
    return scenario.model_copy(
        update={"limits": scenario.limits.model_copy(update={"max_turns": max_turns})}
    )


def system_prompt(call: tuple[list[ChatMessage], Any]) -> str:
    return call[0][0]["content"]


def speaker_of(call: tuple[list[ChatMessage], Any]) -> str:
    match = NEXT_MESSAGE.search(call[0][-1]["content"])
    assert match is not None
    return match.group(1)


async def test_alternation_and_natural_end(minimal_scenario: Scenario) -> None:
    scenario = minimal_scenario.model_copy(
        update={"counterparts": minimal_scenario.counterparts[:1]}
    )
    provider = FakeProvider(
        scripted(
            {
                "Alex": ["a1", "a2", "a3 [CONVERSATION OVER]"],
                "Dana": ["d1", "d2", "d3 [CONVERSATION OVER]"],
            }
        )
    )
    result = await run_conversation(scenario, scenario.strategies[0], provider, seed=1)

    assert [t.speaker for t in result.turns] == ["Alex", "Dana"] * 3
    assert result.ended_naturally
    assert all("[CONVERSATION OVER]" not in t.text for t in result.turns)
    assert len(provider.calls) == 6
    assert result.usage.calls == 6


async def test_max_turns_bound(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(scripted({}))
    scenario = with_limit(minimal_scenario, 5)
    result = await run_conversation(scenario, scenario.strategies[0], provider, seed=1)

    assert len(provider.calls) == 5
    assert not result.ended_naturally


async def test_joiner_announced_and_speaks_next(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(scripted({}))
    scenario = with_limit(minimal_scenario, 8)
    result = await run_conversation(scenario, scenario.strategies[0], provider, seed=1)

    note = result.turns[4]
    assert note.speaker == "system"
    assert "Priya" in note.text
    assert result.turns[5].speaker == "Priya"
    assert result.turns[5].index == note.index == 4

    priya_call = next(c for c in provider.calls if speaker_of(c) == "Priya")
    assert "Dana" in system_prompt(priya_call)
    early = [system_prompt(c) for c in provider.calls[:4] if speaker_of(c) == "Dana"]
    assert early
    assert all("Priya" not in prompt for prompt in early)


async def test_empty_replies_not_recorded(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(scripted({}, default=""))
    scenario = with_limit(minimal_scenario, 4)
    result = await run_conversation(scenario, scenario.strategies[0], provider, seed=1)

    assert result.turns == []
    assert len(provider.calls) == 4
    assert not result.ended_naturally


async def test_only_end_marker_ends_without_turn(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(
        scripted(
            {"Alex": ["hi", "[CONVERSATION OVER]"], "Dana": ["hello", "bye [CONVERSATION OVER]"]}
        )
    )
    result = await run_conversation(
        minimal_scenario, minimal_scenario.strategies[0], provider, seed=1
    )

    assert [t.text for t in result.turns] == ["hi", "hello", "bye"]
    assert result.ended_naturally


async def test_only_the_protagonist_gets_the_approach_and_reads_it_last(
    minimal_scenario: Scenario,
) -> None:
    provider = FakeProvider(scripted({}))
    scenario = with_limit(minimal_scenario, 2)
    await run_conversation(scenario, scenario.strategies[1], provider, seed=1)

    (alex, _), (dana, _) = provider.calls
    request, approach = alex[-1]["content"].split("Write Alex's next message.")
    assert "Build rapport before asking." in approach
    assert "Build rapport before asking." not in request + alex[0]["content"]
    assert all("Build rapport" not in message["content"] for message in dana)


async def test_persona_model_override_used(minimal_scenario: Scenario) -> None:
    models: list[str | None] = []

    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        models.append(model)
        return "ok"

    dana = minimal_scenario.counterparts[0].model_copy(update={"model": "big-model"})
    scenario = with_limit(minimal_scenario.model_copy(update={"counterparts": [dana]}), 2)
    await run_conversation(scenario, scenario.strategies[0], FakeProvider(respond), seed=1)

    assert models == [None, "big-model"]


async def _mood_line(scenario: Scenario, seed: int) -> str:
    provider = FakeProvider(scripted({}))
    await run_conversation(with_limit(scenario, 2), scenario.strategies[0], provider, seed=seed)
    prompt = system_prompt(provider.calls[0])
    return next(line for line in prompt.splitlines() if line.startswith("Today:"))


async def test_seed_picks_mood_deterministically(minimal_scenario: Scenario) -> None:
    assert await _mood_line(minimal_scenario, 7) == await _mood_line(minimal_scenario, 7)
    moods = {await _mood_line(minimal_scenario, seed) for seed in range(20)}
    assert len(moods) >= 2


async def test_on_turn_called_for_every_turn(minimal_scenario: Scenario) -> None:
    seen: list[Turn] = []

    async def record(turn: Turn) -> None:
        seen.append(turn)

    scenario = with_limit(minimal_scenario, 8)
    result = await run_conversation(
        scenario, scenario.strategies[0], FakeProvider(scripted({})), seed=1, on_turn=record
    )

    assert "system" in {turn.speaker for turn in seen}  # Priya joins
    assert seen == result.turns


def _pair(scenario: Scenario) -> Scenario:
    return scenario.model_copy(update={"counterparts": scenario.counterparts[:1]})


async def test_the_other_side_can_keep_the_conversation_open(minimal_scenario: Scenario) -> None:
    scenario = _pair(minimal_scenario)
    replies = {
        "Alex": ["a1 [CONVERSATION OVER]", "a2", "a3"],
        "Dana": ["wait", "d2 [CONVERSATION OVER]", "d3"],
    }
    provider = FakeProvider(scripted(replies))
    result = await run_conversation(
        with_limit(scenario, 6), scenario.strategies[0], provider, seed=1
    )

    assert len(result.turns) == 6
    assert not result.ended_naturally


async def test_insisting_on_leaving_ends_the_conversation(minimal_scenario: Scenario) -> None:
    scenario = _pair(minimal_scenario)
    replies = {
        "Alex": ["I am leaving. [CONVERSATION OVER]", "Goodbye. [CONVERSATION OVER]"],
        "Dana": ["Please stay."],
    }
    result = await run_conversation(
        scenario, scenario.strategies[0], FakeProvider(scripted(replies)), seed=1
    )

    assert [t.speaker for t in result.turns] == ["Alex", "Dana", "Alex"]
    assert result.ended_naturally


async def test_only_the_last_turns_are_told_time_is_short(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(scripted({}))
    scenario = with_limit(_pair(minimal_scenario), 8)
    await run_conversation(scenario, scenario.strategies[0], provider, seed=1)

    prompts = [system_prompt(call) for call in provider.calls]
    assert ["Time is nearly up" in p for p in prompts] == [False] * 5 + [True] * 2 + [False]
    assert ["This is the last message" in p for p in prompts] == [False] * 7 + [True]


async def test_counterparts_do_not_shut_out_the_protagonist(minimal_scenario: Scenario) -> None:
    replies = {"Dana": ["d1", "d2", "Priya, over to you."] * 3, "Priya": ["As Dana said, no."] * 5}
    provider = FakeProvider(scripted(replies, default="Dana, what do you think?"))
    scenario = with_limit(minimal_scenario, 12)
    result = await run_conversation(scenario, scenario.strategies[0], provider, seed=1)

    speakers = [turn.speaker for turn in result.turns if turn.speaker != "system"]
    assert "Priya" in speakers
    assert all("Alex" in speakers[i : i + 3] for i in range(len(speakers) - 2))


async def test_protagonist_answers_a_counterpart_in_the_last_turn(
    minimal_scenario: Scenario,
) -> None:
    replies = {"Alex": ["a1", "a2", "a3"], "Dana": ["d1", "d2"], "Priya": ["p1", "Ask Dana."]}
    provider = FakeProvider(scripted(replies, default="Priya, can you confirm?"))
    for limit in range(5, 12):
        scenario = with_limit(minimal_scenario, limit)
        result = await run_conversation(scenario, scenario.strategies[0], provider, seed=1)
        assert "Alex" in {turn.speaker for turn in result.turns[-2:]}


async def test_personas_are_told_not_to_invent_facts(minimal_scenario: Scenario) -> None:
    provider = FakeProvider(scripted({}))
    scenario = with_limit(minimal_scenario, 2)
    await run_conversation(scenario, scenario.strategies[0], provider, seed=1)

    assert all("Do not make up" in system_prompt(call) for call in provider.calls)
