import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from convosim import cli
from convosim.builder import DraftFailed, DraftResult, draft_scenario, find_hints
from convosim.builder.draft import MAX_CALLS, MAX_DESCRIPTION
from convosim.builder.form import DraftForm
from convosim.models import OutcomeSpec, Scenario, Usage
from convosim.providers.fake import FakeProvider
from convosim.scenario_io import load_scenario, scenario_from_yaml, scenario_to_yaml
from typer.testing import CliRunner


def person(name: str, *, joins_later: bool = False) -> dict[str, Any]:
    return {
        "name": name,
        "role": "Flatmate",
        "background": "Shares the flat.",
        "wants": f"{name} wants to avoid the subject",
        "first_objection": f"{name} thinks it can wait",
        "limit": f"{name} has no money until payday.",
        "would_change_their_mind": "Paying in two parts",
        "main_person_tells_them": "I would take 170 euro now and 170 in February",
        "moods": ["tired after work", "in a good mood"],
        "warmth": 5,
        "patience": 1,
        "openness": 3,
        "directness": 2,
        "joins_later": joins_later,
    }


@pytest.fixture
def form() -> dict[str, Any]:
    return {
        "title": "Ask for the rent",
        "situation": "Tom owes Alex 340 euro.",
        "main_person": {
            "name": "Alex",
            "role": "Flatmate",
            "background": "Pays on time.",
            "private_facts": "Alex would accept two payments.",
        },
        "others": [
            person("Tom"),
            person("Mia", joins_later=True)
            | {
                "wants": "Peace in the kitchen",
                "first_objection": "Mia thinks it is not her business",
                "limit": "Mia will not take sides, because both are friends",
                "would_change_their_mind": "Seeing that the electricity could be cut off",
                "main_person_tells_them": "Alex says, 'We got the final notice.'",
            },
        ],
        "approaches": [
            {"name": "Approach 1: Facts first", "instructions": "Show the bills."},
            {"name": "Ask what is wrong", "instructions": "Find out why it is late."},
        ],
        "goal": {"statement": "Tom agreed to pay by January", "needs_agreement": True},
        "endings": ["Agreed a date", "Put off", "put off"],
    }


def replies(*texts: str) -> FakeProvider:
    queue = list(texts)
    responder: Callable[..., str] = lambda *_: queue.pop(0)  # noqa: E731
    return FakeProvider(responder)


async def draft(form: dict[str, Any]) -> Scenario:
    return (await draft_scenario("Tom owes me money", replies(json.dumps(form)))).scenario


async def test_a_form_becomes_a_scenario_that_can_be_saved(form: dict[str, Any]) -> None:
    scenario = await draft(form)
    assert scenario.id == "ask_for_the_rent"
    assert [s.name for s in scenario.strategies] == ["Facts first", "Ask what is wrong"]
    assert [p.joins_at_turn for p in scenario.counterparts] == [0, 4]
    brief = scenario.counterparts[0].private_brief
    assert "avoid the subject." in brief and "payday." in brief and "two parts." in brief
    assert scenario_from_yaml(scenario_to_yaml(scenario)) == scenario


async def test_your_side_is_given_what_would_change_each_mind(form: dict[str, Any]) -> None:
    scenario = await draft(form)
    assert scenario.protagonist.private_brief.splitlines() == [
        "Alex would accept two payments.",
        "What Alex can bring up:",
        "- To Tom: I would take 170 euro now and 170 in February.",
        "- To Mia: Alex says, 'We got the final notice.'",
        "Alex's goal: Tom agreed to pay by January. Ask for it in plain words before the end.",
    ]


async def test_your_side_varies_in_how_it_comes_across(form: dict[str, Any]) -> None:
    traits = (await draft(form)).protagonist.traits
    assert {name for name, trait in traits.items() if trait.varies} == {"warmth", "directness"}


async def test_your_side_asks_only_when_the_goal_is_a_yes(form: dict[str, Any]) -> None:
    form["goal"]["needs_agreement"] = False
    assert "Ask for it" not in (await draft(form)).protagonist.private_brief


async def test_drafted_people_know_when_to_agree_and_when_to_refuse(form: dict[str, Any]) -> None:
    brief = (await draft(form)).counterparts[0].private_brief
    assert "It is enough to hear this, or something as good: I would take 170 euro" in brief
    assert "Once it has been said, agree as far as the limit allows." in brief
    assert "If it is missing or dodged, ask once more and then refuse." in brief


async def test_an_objection_is_not_a_limit(form: dict[str, Any]) -> None:
    lines = (await draft(form)).counterparts[0].private_brief.splitlines()
    objection = "Why Tom says no at first: Tom thinks it can wait."
    assert f"{objection} Say so before agreeing to anything." in lines
    assert "Tom's limit: Tom has no money until payday." in lines


async def test_the_goal_is_written_before_the_limits_that_must_allow_it() -> None:
    fields = list(DraftForm.model_fields)
    assert fields.index("goal") < fields.index("others")


async def test_drafted_people_vary_around_their_usual_character(form: dict[str, Any]) -> None:
    traits = (await draft(form)).counterparts[0].traits
    assert {name: (t.low, t.high) for name, t in traits.items()} == {
        "warmth": (4, 5),
        "patience": (1, 2),
        "openness": (2, 4),
        "directness": (1, 3),
    }


async def test_the_goal_decides_success(form: dict[str, Any]) -> None:
    goal, ending, _ = (await draft(form)).outcomes
    assert goal.without_agreement == [False]
    assert "Tom agreed to pay by January." in goal.description
    assert ending.categories == ["agreed_a_date", "put_off"]

    form["goal"]["needs_agreement"] = False
    assert (await draft(form)).outcomes[0].without_agreement is None


async def test_the_forms_own_name_for_you_never_reaches_the_scenario(form: dict[str, Any]) -> None:
    # The local model does this. See the flatmate and medicine drafts in judge_goal_cases.json.
    form["main_person"]["role"] = "main_person"
    form["situation"] = "The main_person pays the bills. Tom owes main_person 340 euro."
    form["others"][0]["would_change_their_mind"] = "Main_person's offer to split it"
    scenario = await draft(form)
    assert scenario.situation == "Alex pays the bills. Tom owes Alex 340 euro."
    assert "mind: Alex's offer to split it." in scenario.counterparts[0].private_brief
    assert "main_person" not in scenario.model_dump_json().casefold()
    assert scenario.protagonist.role not in ("", "Alex")


@pytest.mark.parametrize(
    "name",
    ["1. Facts first", "1) Facts first", "1 - Facts first", "Option 1 - Facts first"],
)
async def test_numbering_is_taken_off_an_approach(form: dict[str, Any], name: str) -> None:
    form["approaches"][0]["name"] = name
    assert (await draft(form)).strategies[0].name == "Facts first"


@pytest.mark.parametrize(
    "name", ["90-day trial first", "50-50 split", "3.5% now, more later", "1:1 over coffee"]
)
async def test_a_figure_in_the_name_of_an_approach_is_kept(form: dict[str, Any], name: str) -> None:
    form["approaches"][0]["name"] = name
    assert (await draft(form)).strategies[0].name == name


@pytest.mark.parametrize(
    ("endings", "options"),
    [
        (["Einigung später", "Abgelehnt"], ["einigung_später", "abgelehnt"]),
        (["达成协议", "谈判破裂"], ["达成协议", "谈判破裂"]),
        (["समझौता हुआ", "बात टली"], ["समझौता_हुआ", "बात_टली"]),
        (["3 month deal", "6 month deal"], ["3_month_deal", "6_month_deal"]),
        (["👍", "👎"], ["👍", "👎"]),
    ],
)
async def test_endings_stay_readable_and_apart_in_any_language(
    form: dict[str, Any], endings: list[str], options: list[str]
) -> None:
    form["endings"] = endings
    assert (await draft(form)).outcomes[1].categories == options


async def test_a_sentence_that_already_ends_gets_no_second_full_stop(form: dict[str, Any]) -> None:
    form["others"][0] |= {"wants": "汤姆不想谈钱。", "limit": "Tom kann erst im März zahlen …"}
    brief = (await draft(form)).counterparts[0].private_brief
    assert "汤姆不想谈钱。\n" in brief
    assert "im März zahlen …\n" in brief


async def test_someone_is_always_there_from_the_start(form: dict[str, Any]) -> None:
    form["others"] = [person("Tom", joins_later=True), person("Mia", joins_later=True)]
    assert [p.joins_at_turn for p in (await draft(form)).counterparts] == [0, 4]


async def test_an_invalid_form_is_sent_back_with_the_reason(form: dict[str, Any]) -> None:
    clash = form | {"others": [person("Alex")]}
    provider = replies("{}", json.dumps(clash), json.dumps(form))
    result = await draft_scenario("Tom owes me money", provider)
    assert result.usage.calls == 3
    assert "names must be unique" in provider.calls[2][0][-1]["content"]


async def test_the_model_is_told_what_each_field_is_for(form: dict[str, Any]) -> None:
    provider = replies(json.dumps(form))
    await draft_scenario("Tom owes me money", provider)
    prompt = provider.calls[0][0][0]["content"]
    assert "- situation: Two or three sentences in the third person" in prompt
    assert "- others.limit: By name: what this person will not do" in prompt


async def test_drafting_gives_up_after_a_few_calls() -> None:
    with pytest.raises(DraftFailed) as failure:
        await draft_scenario("Tom owes me money", replies(*["no"] * 9))
    assert failure.value.usage.calls == MAX_CALLS


@pytest.mark.parametrize("description", ["", "  ", "x" * (MAX_DESCRIPTION + 1)])
async def test_an_unusable_description_makes_no_call(description: str) -> None:
    provider = replies()
    with pytest.raises(ValueError, match="descri"):
        await draft_scenario(description, provider)
    assert provider.calls == []


async def test_a_full_draft_has_no_hints(form: dict[str, Any]) -> None:
    assert find_hints(await draft(form)) == []


async def test_hints_name_the_weak_fields(form: dict[str, Any]) -> None:
    scenario = await draft(form)
    tom, mia = scenario.counterparts
    first, second = scenario.strategies
    thin = scenario.model_copy(
        update={
            "counterparts": [
                tom.model_copy(update={"private_brief": "Be nice."}),
                mia.model_copy(update={"private_brief": "Be nice!"}),
            ],
            "strategies": [
                first,
                second.model_copy(update={"instructions": "Show the bills!"}),
            ],
            "outcomes": [OutcomeSpec(name="result", description="It went well.", type="boolean")],
        }
    )
    assert [hint.field for hint in find_hints(thin)] == [
        "counterparts.0.private_brief",
        "counterparts.1.private_brief",
        "counterparts.1.private_brief",
        "strategies.1.instructions",
        "outcomes.0.name",
    ]
    fixed = tom.model_copy(update={"moods": [], "traits": {}})
    same = scenario.model_copy(update={"counterparts": [fixed, mia]})
    assert [hint.field for hint in find_hints(same)] == ["counterparts.0.traits"]
    alone = scenario.model_copy(update={"strategies": [first]})
    assert [hint.field for hint in find_hints(alone)] == ["strategies"]


async def test_new_writes_a_draft_and_never_overwrites(
    form: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scenario = await draft(form)

    async def drafted(*_: object, **__: object) -> DraftResult:
        return DraftResult(scenario, Usage())

    monkeypatch.setattr(cli, "draft_scenario", drafted)
    path = tmp_path / "tom.yaml"
    # Typer runs its own event loop, so it needs a thread of its own here.

    def invoke() -> int:
        arguments = ["new", "Tom owes me money", "--provider", "fake", "--out", str(path)]
        return CliRunner().invoke(cli.app, arguments).exit_code

    assert await asyncio.to_thread(invoke) == 0
    assert load_scenario(path) == scenario
    assert await asyncio.to_thread(invoke) == cli.EXIT_USAGE
