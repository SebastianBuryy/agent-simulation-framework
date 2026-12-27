import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from convosim import cli
from convosim.builder import Answered, DraftFailed, DraftResult, draft_scenario, find_hints
from convosim.builder.account import MAX_DESCRIPTION
from convosim.builder.assemble import (
    LIMIT,
    NO_FACTS,
    NO_REPEATS,
)
from convosim.builder.draft import MAX_CALLS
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
        "real_worry": f"{name} is afraid of having to move out",
        "on_main_persons_side": False,
        "has_to_agree": True,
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
        "facts": ["Tom has not paid since autumn", "The rent is 340 euro"],
        "title": "Ask for the rent",
        "situation": "Tom owes Alex 340 euro.",
        "main_person": {
            "name": "Alex",
            "role": "Flatmate",
            "background": "Pays on time.",
            "wants": "Alex wants the rent back.",
            "why_words": None,
            "why": None,
        },
        "others": [
            person("Tom"),
            person("Mia", joins_later=True)
            | {
                "wants": "Peace in the kitchen",
                "first_objection": "Mia thinks it is not her business",
                "real_worry": "Mia fears a fight",
            },
        ],
        "approaches": [
            {"name": "Approach 1: Facts first", "instructions": "Show the bills."},
            {"name": "Ask what is wrong", "instructions": "Find out why it is late."},
        ],
        "goal": {
            "either_would_do": False,
            "parts": ["A date"],
            "statement": "Tom agreed to pay and to do it by January",
            "settling_words": None,
            "least": None,
            "needs_agreement": True,
        },
        "endings_if_met": ["Agreed a date"],
        "ending_without_agreement": "No agreement",
        "endings_if_not": ["Put off", "put off"],
    }


LINES = {
    "fact": "Tom could pay 170 euro now and 170 in February",
}


# Two for each of the two facts and of the strongest ones for the two people, and one for the
# objection and the worry of both.
CHECKS = 2 * (2 + 2) + 2 * 2


def replies(
    *forms: str,
    lines: str = json.dumps(LINES),
    made_up: str = "nothing",
    no_argument: str = "nothing",
    kind: str = "manner",
) -> FakeProvider:
    """Answers each kind of question. Only the replies to the form are taken one by one.

    Texts containing `made_up` are taken for guesses, and those with `no_argument` for `kind`.
    """
    queue = list(forms)

    def respond(messages: Any, _: object, schema: dict[str, Any] | None) -> str:
        asked = (schema or {}).get("properties", {})
        if "fact" in asked:
            return lines
        if "verdict" in asked:
            checked = messages[-1]["content"].splitlines()[-1]
            if "made_up" in asked["verdict"]["enum"]:
                return json.dumps({"verdict": "made_up" if made_up in checked else "told"})
            return json.dumps({"verdict": kind if no_argument in checked else "fact"})
        return queue.pop(0)

    return FakeProvider(respond)


def forms_sent(provider: FakeProvider) -> list[list[Any]]:
    return [
        messages
        for messages, schema in provider.calls
        if "approaches" in (schema or {}).get("properties", {})
    ]


async def draft(form: dict[str, Any], **answers: str) -> Scenario:
    provider = replies(json.dumps(form), **answers)
    return (await draft_scenario("Tom owes me money", provider)).scenario


async def test_the_answers_to_questions_go_into_the_draft(form: dict[str, Any]) -> None:
    provider = replies(json.dumps(form))
    answers = [Answered(question="Why has he not paid?", answer="He lost his job")]
    await draft_scenario("Tom owes me money", provider, answers=answers)
    for messages, _ in provider.calls[:2]:
        assert "Why has he not paid?" in messages[-1]["content"]
        assert "He lost his job" in messages[-1]["content"]


async def test_a_figure_from_an_answer_is_not_invented(form: dict[str, Any]) -> None:
    form["goal"] |= {"statement": "Tom agreed to pay 340 euro"}
    answers = [Answered(question="How much is it?", answer="340 euro")]
    provider = replies(json.dumps(form))
    drafted = await draft_scenario("Tom owes me money", provider, answers=answers)
    assert "340" in drafted.scenario.outcomes[0].description


async def test_the_user_knows_what_they_would_settle_for(form: dict[str, Any]) -> None:
    form["goal"] |= {"least": "Tom pays half", "settling_words": "happy with half"}
    provider = replies(json.dumps(form))
    drafted = await draft_scenario("Tom owes me money. I am happy with half", provider)
    brief = drafted.scenario.protagonist.private_brief
    assert "Only if that is refused, Alex would settle for this: Tom pays half." in brief


async def test_says_nothing_about_settling_when_the_user_did_not(form: dict[str, Any]) -> None:
    assert "settle" not in (await draft(form)).protagonist.private_brief


async def test_the_fallback_is_not_something_to_bring_up(form: dict[str, Any]) -> None:
    form["goal"] |= {"least": "Tom pays half before Easter", "settling_words": "happy with half"}
    form["facts"].append("Alex would be happy if Tom pays half before Easter")
    provider = replies(json.dumps(form))
    drafted = await draft_scenario("Tom owes me money. I am happy with half", provider)
    assert "Alex would be happy" not in drafted.scenario.protagonist.private_brief


async def test_what_the_user_suspects_is_not_a_fact_to_bring_up(form: dict[str, Any]) -> None:
    form["facts"].append("Alex suspects Tom is afraid of having to move out")
    assert "suspects" not in (await draft(form)).protagonist.private_brief


@pytest.mark.parametrize(
    ("kind", "sentence"),
    [
        ("manner", "Tom laughs it off when he is asked for money"),
        ("who", "Tom shares the flat with Alex"),
        ("wish", "Alex wants a date by January"),
        ("against", "Tom says he will get to it"),
    ],
)
async def test_what_is_no_argument_is_not_brought_up(
    form: dict[str, Any], kind: str, sentence: str
) -> None:
    form["facts"].append(sentence)
    brief = (await draft(form, no_argument=sentence, kind=kind)).protagonist.private_brief
    assert sentence not in brief
    assert "Tom has not paid since autumn" in brief


async def test_the_strongest_fact_has_to_be_an_argument_too(form: dict[str, Any]) -> None:
    wish = json.dumps({"fact": "Alex would love to have the money by January"})
    brief = (await draft(form, lines=wish, no_argument="would love")).protagonist.private_brief
    assert "would love" not in brief


async def test_facts_stay_when_none_of_them_is_an_argument(form: dict[str, Any]) -> None:
    brief = (await draft(form, no_argument="")).protagonist.private_brief
    assert "- Tom has not paid since autumn." in brief


async def test_a_made_up_fact_is_not_brought_up(form: dict[str, Any]) -> None:
    form["facts"].append("Alex has asked three times")
    brief = (await draft(form, made_up="three times")).protagonist.private_brief
    assert "three times" not in brief
    assert "- Tom has not paid since autumn." in brief


async def test_without_facts_your_side_is_told_not_to_make_any_up(form: dict[str, Any]) -> None:
    scenario = await draft(form, made_up="")
    assert NO_FACTS.format(name="Alex") in scenario.protagonist.private_brief
    assert "Tom has not paid" not in scenario.protagonist.private_brief
    hints = [hint for hint in find_hints(scenario) if hint.field == "protagonist.private_brief"]
    assert len(hints) == 1
    assert "speaks for you" in hints[0].message


@pytest.mark.parametrize(
    ("why_words", "is_kept"),
    [("I need it for my own rent", True), ("the kids need shoes", False), (None, False)],
)
async def test_your_reason_has_to_be_in_your_own_words(
    form: dict[str, Any], why_words: str | None, is_kept: bool
) -> None:
    form["main_person"] |= {"why_words": why_words, "why": "Alex needs it for the rent."}
    provider = replies(json.dumps(form))
    drafted = await draft_scenario("Tom owes me money. I need it for my own rent.", provider)
    brief = drafted.scenario.protagonist.private_brief
    assert ("Alex needs it for the rent." in brief) is is_kept


async def test_you_are_known_by_your_role_when_you_say_nothing_else(form: dict[str, Any]) -> None:
    form["main_person"]["background"] = None
    assert (await draft(form)).protagonist.public_profile == "Flatmate"


async def test_marks_what_the_user_did_not_say_as_a_guess(form: dict[str, Any]) -> None:
    form["others"][0]["real_worry"] = "Tom is afraid of moving out"
    scenario = await draft(form, made_up="moving out")
    assert scenario.guesses == ["Tom is afraid of moving out."]
    assert scenario.counterparts[0].worry in scenario.guesses


async def test_a_draft_without_guesses_has_none(form: dict[str, Any]) -> None:
    assert (await draft(form)).guesses == []


async def test_whoever_is_on_your_side_has_nothing_to_guess(form: dict[str, Any]) -> None:
    form["others"][1]["on_main_persons_side"] = True
    assert (await draft(form, made_up="Mia")).guesses == []


async def test_what_a_question_suggests_is_not_what_the_user_would_settle_for(
    form: dict[str, Any],
) -> None:
    form["goal"] |= {"least": "Tom pays half", "settling_words": "be happy with half"}
    answers = [Answered(question="Would you be happy with half?", answer="No, all of it")]
    provider = replies(json.dumps(form))
    drafted = await draft_scenario("Tom owes me money", provider, answers=answers)
    assert drafted.scenario.compromise is None


async def test_a_form_becomes_a_scenario_that_can_be_saved(form: dict[str, Any]) -> None:
    scenario = await draft(form)
    assert scenario.id == "ask_for_the_rent"
    assert [s.name for s in scenario.strategies] == ["Facts first", "Ask what is wrong"]
    assert [p.joins_at_turn for p in scenario.counterparts] == [0, 4]
    brief = scenario.counterparts[0].private_brief
    assert "avoid the subject." in brief
    assert scenario_from_yaml(scenario_to_yaml(scenario)) == scenario


async def test_your_side_is_given_the_facts_and_what_to_say(form: dict[str, Any]) -> None:
    form["others"][1]["on_main_persons_side"] = True
    scenario = await draft(form)
    assert scenario.protagonist.private_brief.splitlines() == [
        "Alex wants the rent back.",
        "What Alex can bring up:",
        "- Tom has not paid since autumn.",
        "- The rent is 340 euro.",
        "- Tom could pay 170 euro now and 170 in February.",
        NO_REPEATS,
        "Alex's goal: Tom agreed to pay and to do it by January. "
        "Ask for it in plain words before the end.",
    ]


async def test_a_fact_that_only_repeats_others_is_left_out(form: dict[str, Any]) -> None:
    repeated = "Tom has not paid the rent of 340 euro since autumn."
    brief = (await draft(form, lines=json.dumps({"fact": repeated}))).protagonist.private_brief
    assert "- Tom has not paid since autumn." in brief
    assert repeated not in brief


async def test_a_new_figure_makes_a_fact_worth_keeping(form: dict[str, Any]) -> None:
    changed = "Tom has not paid the rent of 390 euro since autumn."
    brief = (await draft(form, lines=json.dumps({"fact": changed}))).protagonist.private_brief
    assert changed in brief


async def test_someone_on_your_side_needs_no_convincing(form: dict[str, Any]) -> None:
    form["others"][1]["on_main_persons_side"] = True
    tom, mia = (await draft(form)).counterparts
    assert "Mia is on Alex's side" in mia.private_brief
    assert (mia.reason, mia.worry) == ("", "")
    assert tom.reason and tom.worry


async def test_someone_always_has_to_be_convinced(form: dict[str, Any]) -> None:
    for other in form["others"]:
        other["on_main_persons_side"] = True
    assert all(p.reason for p in (await draft(form)).counterparts)


async def test_a_limit_never_rules_out_the_goal(form: dict[str, Any]) -> None:
    brief = (await draft(form)).counterparts[0].private_brief
    assert f"Tom's limit: {LIMIT}Tom agreed to pay and to do it by January." in brief


async def test_your_lines_are_written_from_your_own_words(form: dict[str, Any]) -> None:
    provider = replies(json.dumps(form))
    await draft_scenario("Tom owes me money. I kept the receipts.", provider)
    asked = [m[-1]["content"] for m, s in provider.calls if "fact" in (s or {})["properties"]]
    assert len(asked) == 2
    assert all("I kept the receipts." in question for question in asked)


async def test_a_draft_does_without_the_strongest_fact(form: dict[str, Any]) -> None:
    brief = (await draft(form, lines="{}")).protagonist.private_brief
    assert "- Tom has not paid since autumn." in brief


async def test_your_name_is_known_before_the_facts_are_listed(form: dict[str, Any]) -> None:
    provider = replies(json.dumps(form))
    await draft_scenario("Tom owes me money", provider)
    fields = list((provider.calls[0][1] or {})["properties"])
    assert fields.index("main_person") < fields.index("facts")


async def test_your_side_varies_in_how_it_comes_across(form: dict[str, Any]) -> None:
    traits = (await draft(form)).protagonist.traits
    assert {name for name, trait in traits.items() if trait.varies} == {"warmth", "directness"}


async def test_your_side_asks_only_when_the_goal_is_a_yes(form: dict[str, Any]) -> None:
    form["goal"]["needs_agreement"] = False
    assert "Ask for it" not in (await draft(form)).protagonist.private_brief


async def test_your_side_is_not_told_what_would_change_their_mind(form: dict[str, Any]) -> None:
    scenario = await draft(form)
    assert "move out" in scenario.counterparts[0].worry
    assert "move out" not in scenario.protagonist.private_brief
    assert not any("170 euro" in person.private_brief for person in scenario.counterparts)


async def test_the_reason_and_the_worry_are_fields_of_their_own(form: dict[str, Any]) -> None:
    tom = (await draft(form)).counterparts[0]
    assert tom.reason == "Tom thinks it can wait."
    assert tom.worry == "Tom is afraid of having to move out."


async def test_news_has_no_limit_to_agree_to(form: dict[str, Any]) -> None:
    form["goal"]["needs_agreement"] = False
    assert LIMIT not in (await draft(form)).counterparts[0].private_brief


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
    assert "Tom agreed to pay and to do it by January." in goal.description
    assert ending.categories == ["agreed_a_date", "no_agreement", "put_off"]
    assert ending.without_agreement == ["no_agreement", "put_off"]

    form["goal"]["needs_agreement"] = False
    goal, ending, _ = (await draft(form)).outcomes
    assert goal.without_agreement is None
    assert ending.without_agreement is None


async def test_an_ending_cannot_be_both_good_and_bad(form: dict[str, Any]) -> None:
    form["endings_if_not"] = ["agreed a date"]
    ending = (await draft(form)).outcomes[1]
    assert ending.categories == ["agreed_a_date", "no_agreement"]
    assert ending.without_agreement == ["no_agreement"]


async def test_a_draft_needs_an_ending_without_the_goal(form: dict[str, Any]) -> None:
    same = form | {"ending_without_agreement": "agreed a date", "endings_if_not": []}
    provider = replies(json.dumps(same), json.dumps(form))
    await draft_scenario("Tom owes me money", provider)
    assert "ending_without_agreement" in forms_sent(provider)[1][-1]["content"]


async def test_a_draft_in_the_wrong_language_is_sent_back(form: dict[str, Any]) -> None:
    german = form | {"goal": form["goal"] | {"statement": "Tom stimmt einem Plan zu"}}
    provider = replies(json.dumps(form), json.dumps(german))
    result = await draft_scenario(
        "Tom schuldet mir seit Monaten Geld und weicht mir aus.", provider
    )
    assert "language" in forms_sent(provider)[1][-1]["content"]
    assert "Tom stimmt einem Plan zu" in result.scenario.outcomes[0].description


@pytest.mark.parametrize(
    ("needed", "said_by"),
    [([True, False], None), ([True, True], ["Tom", "Mia"]), ([False, False], None)],
    ids=["one", "both", "nobody"],
)
async def test_everyone_whose_yes_is_needed_has_to_give_it(
    form: dict[str, Any], needed: list[bool], said_by: list[str] | None
) -> None:
    for other, has_to_agree in zip(form["others"], needed, strict=True):
        other["has_to_agree"] = has_to_agree
    assert (await draft(form)).outcomes[0].said_by == said_by


async def test_news_needs_nobodys_yes(form: dict[str, Any]) -> None:
    form["goal"]["needs_agreement"] = False
    assert (await draft(form)).outcomes[0].said_by is None


@pytest.mark.parametrize(
    ("description", "statement"),
    [
        ("Tom owes me 340 euro", "Tom agreed to pay 340 euro"),
        ("Tom owes me \u20ac1,200", "Tom agreed to pay 1200 euro"),
        ("Tom me debe 1.200 euros", "Tom acepta pagar 1200 euros"),
        ("Tom owes me 340.00", "Tom agreed to pay 340"),
        ("It is 1.5 percent", "Tom agreed to 1.5 percent"),
        ("Tom owes me money", "Tom agreed to pay half"),
    ],
)
async def test_a_goal_may_use_the_figures_you_gave(
    form: dict[str, Any], description: str, statement: str
) -> None:
    form["goal"]["statement"] = statement
    result = await draft_scenario(description, provider := replies(json.dumps(form)))
    assert len(forms_sent(provider)) == 1
    assert statement in result.scenario.outcomes[0].description


@pytest.mark.parametrize(
    ("description", "invented"),
    [("Tom owes me money", "100"), ("We split 400 euro in half", "100"), ("It is 1.5 km", "15")],
)
async def test_an_amount_you_never_named_is_sent_back(
    form: dict[str, Any], description: str, invented: str
) -> None:
    wrong = form | {"goal": form["goal"] | {"statement": f"Tom agreed to pay {invented} euro"}}
    provider = replies(json.dumps(wrong), json.dumps(form))
    result = await draft_scenario(description, provider)
    assert invented in forms_sent(provider)[1][-1]["content"]
    assert "by January" in result.scenario.outcomes[0].description


async def test_the_forms_own_name_for_you_never_reaches_the_scenario(form: dict[str, Any]) -> None:
    # The local model does this. See the flatmate and medicine drafts in judge_goal_cases.json.
    form["main_person"]["role"] = "main_person"
    form["situation"] = "The main_person pays the bills. Tom owes main_person 340 euro."
    form["others"][0]["real_worry"] = "Main_person's offer to split it is not serious"
    scenario = await draft(form)
    assert scenario.situation == "Alex pays the bills. Tom owes Alex 340 euro."
    assert "Alex's offer to split it is not serious." in scenario.counterparts[0].worry
    assert "main_person" not in scenario.model_dump_json().casefold()
    assert scenario.protagonist.role not in ("", "Alex")


@pytest.mark.parametrize("key", ["main_person", "Main_person", "The main person"])
async def test_you_get_an_ordinary_name_if_the_model_gives_none(
    form: dict[str, Any], key: str
) -> None:
    form["main_person"]["name"] = key
    form["others"][0]["name"] = "Alex"
    assert (await draft(form)).protagonist.name == "Sam"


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
    form["endings_if_met"], form["endings_if_not"] = endings[:1], []
    form["ending_without_agreement"] = endings[1]
    assert (await draft(form)).outcomes[1].categories == options


async def test_a_sentence_that_already_ends_gets_no_second_full_stop(form: dict[str, Any]) -> None:
    form["others"][0] |= {"wants": "汤姆不想谈钱。", "real_worry": "Tom kann erst im März zahlen …"}
    tom = (await draft(form)).counterparts[0]
    assert "汤姆不想谈钱。\n" in tom.private_brief
    assert tom.worry.endswith("im März zahlen …")


async def test_someone_is_always_there_from_the_start(form: dict[str, Any]) -> None:
    form["others"] = [person("Tom", joins_later=True), person("Mia", joins_later=True)]
    assert [p.joins_at_turn for p in (await draft(form)).counterparts] == [0, 4]


async def test_an_invalid_form_is_sent_back_with_the_reason(form: dict[str, Any]) -> None:
    clash = form | {"others": [person("Alex")]}
    provider = replies("{}", json.dumps(clash), json.dumps(form))
    result = await draft_scenario("Tom owes me money", provider)
    third = forms_sent(provider)[2]
    assert "names must be unique" in third[-1]["content"]
    # Three forms, the lines for each of two people, and the checks.
    assert result.usage.calls == 3 + 2 + CHECKS


async def test_the_model_is_told_what_each_field_is_for(form: dict[str, Any]) -> None:
    provider = replies(json.dumps(form))
    await draft_scenario("Tom owes me money", provider)
    prompt = provider.calls[0][0][0]["content"]
    assert "- situation: Two or three sentences in the third person" in prompt
    assert "- others.real_worry: A full sentence with their name: a second reason" in prompt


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
    no_reason = {"reason": "", "worry": ""}
    thin = scenario.model_copy(
        update={
            "counterparts": [
                tom.model_copy(update={"private_brief": "Be nice."} | no_reason),
                mia.model_copy(update={"private_brief": "Be nice!"} | no_reason),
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


async def test_the_command_asks_first_when_you_want_it_to(tmp_path: Path) -> None:
    path = tmp_path / "draft.yaml"
    arguments = ["new", "Tom owes me money", "--provider", "fake", "--out", str(path), "--ask"]
    answers = "He says it was too much\n\n\n\n\n"
    result = await asyncio.to_thread(CliRunner().invoke, cli.app, arguments, input=answers)
    assert result.exit_code == 0
    assert "What has Tom said" in result.output
    assert path.exists()


async def test_what_you_would_settle_for_is_scored_apart(form: dict[str, Any]) -> None:
    assert (await draft(form)).compromise is None

    form["goal"] |= {"least": "Tom agreed to pay half by January", "settling_words": "owes me"}
    scenario = await draft(form)
    minimum = scenario.outcomes[-1]
    assert scenario.compromise is not None
    assert scenario.compromise.statement == "Tom agreed to pay half by January."
    assert scenario.compromise.rule.conditions[0].outcome == minimum.name == "minimum_met"
    assert "Tom agreed to pay half by January." in minimum.description
    assert minimum.without_agreement == [False]


async def test_settling_for_the_goal_itself_is_no_compromise(form: dict[str, Any]) -> None:
    form["goal"] |= {"least": f"{form['goal']['statement']}.", "settling_words": "owes me"}
    assert (await draft(form)).compromise is None


async def test_the_least_may_not_name_an_amount_you_did_not(form: dict[str, Any]) -> None:
    wrong = form | {
        "goal": form["goal"]
        | {"least": "Tom agreed to pay 75 euro", "settling_words": "Tom owes me"}
    }
    provider = replies(json.dumps(wrong), json.dumps(form))
    await draft_scenario("Tom owes me money", provider)
    assert "75" in forms_sent(provider)[1][-1]["content"]


@pytest.mark.parametrize("words", [None, "half would do"], ids=["none", "never-said"])
async def test_the_least_is_dropped_unless_you_said_it(
    form: dict[str, Any], words: str | None
) -> None:
    form["goal"] |= {"least": "Tom agreed to pay in 3 parts", "settling_words": words}
    provider = replies(json.dumps(form))
    assert (await draft_scenario("Tom owes me money", provider)).scenario.compromise is None
    assert len(forms_sent(provider)) == 1
