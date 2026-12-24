"""Hints that compare texts: near copies, and edits that a draft's other half missed."""

import json
from pathlib import Path

import pytest
from convosim.builder import draft_scenario, find_hints
from convosim.models import OutcomeSpec, Persona, Scenario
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


async def test_a_new_name_that_the_brief_has_missed_is_pointed_out(draft: Scenario) -> None:
    tom, alex = draft.counterparts[0], draft.protagonist
    renamed = people(draft, tom.model_copy(update={"name": "Thomas"}))
    (hint,) = find_hints(renamed)
    assert hint.field == "counterparts.0.private_brief"
    assert "Tom" in hint.message and "Thomas" in hint.message

    renamed = draft.model_copy(update={"protagonist": alex.model_copy(update={"name": "Sam"})})
    assert fields(renamed) == ["protagonist.private_brief"]
    assert fields(people(draft, tom.model_copy(update={"name": "Tom Baker"}))) == []


async def test_new_words_that_the_other_side_does_not_wait_for_are_pointed_out(
    draft: Scenario,
) -> None:
    alex = draft.protagonist
    brief = alex.private_brief.replace("170 now and 170 next month", "100 now and the rest in May")
    assert brief != alex.private_brief
    edited = draft.model_copy(
        update={"protagonist": alex.model_copy(update={"private_brief": brief})}
    )
    assert fields(edited) == ["counterparts.0.private_brief"]


@pytest.mark.parametrize(
    ("judged", "pursued", "fits"),
    [
        ("True if this holds by the end: Tom paid all 340 euro.", None, False),
        ("Tom paid all 340 euro", None, False),
        ("Tom paid all 340 euro", "Tom paid all 340 euro. Ask for it today.", True),
        ("True if Tom agreed to a date for paying Alex back. Maybe is not enough.", None, True),
    ],
)
async def test_a_goal_that_your_side_does_not_pursue_is_pointed_out(
    draft: Scenario, judged: str, pursued: str | None, fits: bool
) -> None:
    goal, *others = draft.outcomes
    alex, drafted = draft.protagonist, "Tom agreed to a date for paying Alex back."
    assert drafted in goal.description and drafted in alex.private_brief
    brief = alex.private_brief.replace(drafted, pursued or drafted)
    edited = draft.model_copy(
        update={
            "outcomes": [goal.model_copy(update={"description": judged}), *others],
            "protagonist": alex.model_copy(update={"private_brief": brief}),
        }
    )
    assert fields(edited) == ([] if fits else ["protagonist.private_brief"])


async def test_a_scenario_written_by_hand_is_not_compared_with_a_draft(draft: Scenario) -> None:
    by_hand = "You owe Alex money. You will pay if you may split it, and only if they ask nicely."
    tom = draft.counterparts[0].model_copy(update={"private_brief": by_hand})
    alex = draft.protagonist.model_copy(update={"private_brief": "You want your money back."})
    goal = OutcomeSpec(name="paid", description="True if Tom agreed to pay.", type="boolean")
    scenario = people(draft, tom).model_copy(update={"protagonist": alex, "outcomes": [goal]})
    assert find_hints(scenario) == []
