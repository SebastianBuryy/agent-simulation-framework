"""Hints that compare texts to find near copies."""

import json
from pathlib import Path

import pytest
from convosim.builder import draft_scenario, find_hints
from convosim.models import Persona, Scenario
from convosim.providers.fake import FakeProvider

_DATA = Path(__file__).parent / "data" / "judge_goal_cases.json"
_REAL_DRAFTS = json.loads(_DATA.read_text(encoding="utf-8"))["scenarios"]


@pytest.fixture
async def draft() -> Scenario:
    """Alex asks Tom for money. It is what the scripted provider always drafts."""
    return (await draft_scenario("Tom owes me money", FakeProvider())).scenario


def people(scenario: Scenario, *counterparts: Persona) -> Scenario:
    return scenario.model_copy(update={"counterparts": list(counterparts)})


def fields(scenario: Scenario) -> list[str]:
    return [hint.field for hint in find_hints(scenario)]


@pytest.mark.parametrize("name", _REAL_DRAFTS)
def test_drafts_a_real_model_wrote_have_no_hints(name: str) -> None:
    assert find_hints(Scenario.model_validate(_REAL_DRAFTS[name])) == []


async def test_the_same_brief_is_noticed_whoever_comes_first(draft: Scenario) -> None:
    tom = draft.counterparts[0]
    brief = tom.private_brief.replace("Tom", "Mia").replace("keep the peace", "keep things calm")
    mia = tom.model_copy(update={"name": "Mia", "private_brief": brief})
    for first, second in ((tom, mia), (mia, tom)):
        assert "counterparts.1.private_brief" in fields(people(draft, first, second))


async def test_short_briefs_about_different_things_are_not_the_same(draft: Scenario) -> None:
    tom = draft.counterparts[0]
    shared = tom.private_brief[tom.private_brief.index(" Do not reveal this.") :]
    briefs = {
        "Tom": "What Tom wants: Tom wants to be left alone.\n"
        "Why Tom says no at first: Tom is broke.\n"
        "Tom's limit: Tom has no money.\n"
        "What would change Tom's mind: A payment plan. It is enough to hear this, or something "
        "as good: Pay 50 a month.",
        "Mia": "What Mia wants: Mia wants a clean kitchen.\n"
        "Why Mia says no at first: Mia is tired.\n"
        "Mia's limit: Mia hates conflict.\n"
        "What would change Mia's mind: A rota. It is enough to hear this, or something "
        "as good: I clean on Mondays.",
    }
    both = [
        tom.model_copy(update={"name": name, "private_brief": brief + shared})
        for name, brief in briefs.items()
    ]
    assert not any("wants the same" in hint.message for hint in find_hints(people(draft, *both)))


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (
            "Start by discussing how the unpaid bills affect the household budget and shared "
            "responsibilities. Stress the need for a solution now, avoiding accusatory language. "
            "Do not bring up past incidents unrelated to the bills.",
            "Begin by saying how the unpaid bills hurt the household budget and shared "
            "responsibilities. Stress the need for a solution soon, avoiding accusatory language. "
            "Do not bring up old incidents unrelated to the bills.",
        ),
        ("先展示三张账单再问他打算什么时候付钱。", "先展示三张账单再问他打算哪一天付钱。"),
    ],
)
async def test_approaches_that_nearly_match_are_noticed(
    draft: Scenario, first: str, second: str
) -> None:
    strategies = [
        strategy.model_copy(update={"instructions": text})
        for strategy, text in zip(draft.strategies, (first, second), strict=True)
    ]
    assert fields(draft.model_copy(update={"strategies": strategies})) == [
        "strategies.1.instructions"
    ]


async def test_blank_moods_do_not_make_a_person_vary(draft: Scenario) -> None:
    tom = draft.counterparts[0].model_copy(update={"moods": [" "], "traits": {}})
    assert fields(people(draft, tom)) == ["counterparts.0.traits"]
