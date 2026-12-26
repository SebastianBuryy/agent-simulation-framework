import json
from collections.abc import Sequence
from typing import Any

import pytest
from convosim.analysis.advice import Advice, Answer, find_advice, max_calls
from convosim.analysis.exchanges import find_exchanges
from convosim.analysis.game_plan import build_plan
from convosim.analysis.themes import ObjectionTheme
from convosim.models import Agreement, Compromise, Run, RunAnalysis, Scenario, Turn
from convosim.models.traits import TraitLevels, TraitRange
from convosim.providers.base import ChatMessage
from convosim.providers.fake import FakeProvider

TEXTS = ("I would like a raise.", "There is no budget.", "It can start in April.", "Then yes.")


def make_run(
    run_id: str = "direct-000",
    *,
    success: bool = True,
    compromise: bool = False,
    texts: Sequence[str] = TEXTS,
    accepted_at: int | None = None,
    raise_percent: float = 12,
) -> Run:
    speakers = ("Alex", "Dana")
    turns = [Turn(index=i, speaker=speakers[i % 2], text=text) for i, text in enumerate(texts)]
    agreement = (
        Agreement(acceptance_turn=accepted_at, acceptance_quote=texts[accepted_at])
        if (success or compromise) and accepted_at is not None
        else None
    )
    return Run(
        id=run_id,
        strategy=run_id.rsplit("-", 1)[0],
        seed=0,
        status="completed",
        success=success,
        compromise=compromise,
        turns=turns,
        outcome_values={"raise_percent": raise_percent},
        analysis=RunAnalysis(turning_point=None, objections=["No budget"], agreement=agreement),
    )


def theme(*runs: Run) -> ObjectionTheme:
    return ObjectionTheme(label="No budget", run_ids=[r.id for r in runs], examples=["No budget"])


def pick(exchange: int = 0, key: str = "start in April") -> str:
    return json.dumps({"exchange": exchange, "key": key})


def answering(*picks: str, **verdicts: str) -> FakeProvider:
    """Gives `picks` in turn, repeating the last, and passes every check.

    `verdicts` holds other answers, under a word of the question they answer.
    """
    queue = list(picks)

    def respond(
        messages: Sequence[ChatMessage], _: str | None, schema: dict[str, Any] | None
    ) -> str:
        if schema and "verdict" in schema["properties"]:
            question = messages[0]["content"]
            told = [verdict for word, verdict in verdicts.items() if word in question]
            return json.dumps({"verdict": told[0] if told else good_verdict(schema)})
        return queue.pop(0) if len(queue) > 1 else queue[0]

    return FakeProvider(respond)


def good_verdict(schema: dict[str, Any]) -> str:
    verdicts = schema["properties"]["verdict"]["enum"]
    return next(
        v
        for v in ("raised", "gives_ground", "settles", "calm", "not_yet", "clear")
        if v in verdicts
    )


async def advise(scenario: Scenario, runs: list[Run], *picks: str, **verdicts: str) -> Advice:
    return await find_advice(scenario, runs, [theme(*runs)], answering(*picks, **verdicts))


@pytest.fixture
def minimal_scenario(minimal_scenario: Scenario) -> Scenario:
    """A conversation in which Alex needs a yes."""
    first, *others = minimal_scenario.outcomes
    first = first.model_copy(update={"without_agreement": [False]})
    return minimal_scenario.model_copy(update={"outcomes": [first, *others]})


@pytest.fixture
def news(minimal_scenario: Scenario) -> Scenario:
    """A conversation in which there is nothing to agree on."""
    outcomes = [
        outcome.model_copy(update={"without_agreement": None})
        for outcome in minimal_scenario.outcomes
    ]
    return minimal_scenario.model_copy(update={"outcomes": outcomes})


async def test_a_reply_is_shown_between_the_objection_and_the_reaction(
    minimal_scenario: Scenario,
) -> None:
    [answer] = (await advise(minimal_scenario, [make_run()], pick())).answers

    assert answer.concern == "No budget"
    assert answer.exchange and answer.exchange.key == "start in April"
    shown = (answer.exchange.before, answer.exchange.said, answer.exchange.reaction)
    assert tuple(moment.text for moment in shown) == TEXTS[1:]
    assert (answer.exchange.said.run_id, answer.exchange.said.turn_index) == ("direct-000", 2)


async def test_a_wrong_pick_is_repaired(minimal_scenario: Scenario) -> None:
    [answer] = (await advise(minimal_scenario, [make_run()], pick(7), pick())).answers

    assert answer.exchange


@pytest.mark.parametrize("change", ["no_change", "pushes_back", "nonsense"])
async def test_a_reply_that_did_not_help_is_not_recommended(
    minimal_scenario: Scenario, change: str
) -> None:
    [answer] = (await advise(minimal_scenario, [make_run()], pick(), objected=change)).answers

    assert answer.exchange is None


async def test_a_reply_to_something_else_is_no_answer(minimal_scenario: Scenario) -> None:
    advice = await advise(minimal_scenario, [make_run()], pick(), concern="something_else")

    assert advice.answers[0].exchange is None


async def test_the_key_sentence_must_be_your_own(minimal_scenario: Scenario) -> None:
    replies = [pick(key="There is no budget."), pick(key="It can start in April.")]

    [answer] = (await advise(minimal_scenario, [make_run()], *replies)).answers

    assert answer.exchange and answer.exchange.key == "It can start in April."


async def test_a_key_sentence_that_leans_on_others_brings_them_along(
    minimal_scenario: Scenario,
) -> None:
    said = "Let us try April. The budget is new then. If it works, we keep it. Agreed?"
    run = make_run(texts=(*TEXTS[:2], said, TEXTS[3]))
    key = "If it works, we keep it."

    [clear] = (await advise(minimal_scenario, [run], pick(key=key))).answers
    [unclear] = (await advise(minimal_scenario, [run], pick(key=key), leans="unclear")).answers

    assert clear.exchange and clear.exchange.key == key
    # Two sentences more at most, so that it stays short.
    assert unclear.exchange and unclear.exchange.key == (
        "Let us try April. The budget is new then. If it works, we keep it."
    )


async def test_the_reaction_comes_from_the_person_who_objected(minimal_scenario: Scenario) -> None:
    run = make_run()
    run.turns[3].speaker = "Priya"

    [answer] = (await advise(minimal_scenario, [run], pick())).answers

    assert answer.exchange is None


async def test_an_answer_does_not_repeat_the_request(minimal_scenario: Scenario) -> None:
    advice = await advise(minimal_scenario, [make_run(accepted_at=3)], pick())

    assert advice.request
    assert advice.answers[0].exchange is None


async def test_a_reply_after_they_already_offered_it_is_too_late(
    minimal_scenario: Scenario,
) -> None:
    [offered] = (await advise(minimal_scenario, [make_run()], pick(), wants="offered")).answers
    texts = (*TEXTS, "It can start in April.", "Fine.")
    run = make_run(texts=texts, accepted_at=3)
    [settled] = (await advise(minimal_scenario, [run], pick(9), pick())).answers

    assert offered.exchange is None
    assert settled.exchange is None or settled.exchange.before.turn_index < 3


NEWS = ("Hi.", "What is it?", "Your job ends in April.", "No!", "It is final.", "And my pay?")


async def tell(scenario: Scenario, run: Run, **verdicts: str) -> Advice:
    return await advise(scenario, [run], pick(key="job ends"), pick(key="It is final"), **verdicts)


@pytest.mark.parametrize(
    ("verdicts", "is_shown"),
    [({}, True), ({"tone": "angry"}, False), ({"cannot be changed": "no_change"}, False)],
)
async def test_replies_to_bad_news_must_settle_them(
    news: Scenario, verdicts: dict[str, str], is_shown: bool
) -> None:
    advice = await tell(news, make_run(texts=NEWS), **verdicts)

    assert (advice.answers[0].exchange is not None) == is_shown
    # The news itself may come as a shock.
    assert advice.request and advice.request.said.text == "Your job ends in April."


async def test_people_who_join_later_do_not_get_the_news(news: Scenario) -> None:
    late = [
        person.model_copy(update={"joins_at_turn": 2 if person.name == "Dana" else 0})
        for person in news.counterparts
    ]

    advice = await tell(news.model_copy(update={"counterparts": late}), make_run(texts=NEWS))

    assert advice.request is None
    assert advice.answers[0].exchange is None


async def test_an_objection_without_a_usable_pick_is_still_listed(
    minimal_scenario: Scenario,
) -> None:
    advice = await advise(minimal_scenario, [make_run()], pick(7))

    assert [(a.concern, a.exchange) for a in advice.answers] == [("No budget", None)]
    assert advice.request is None


async def test_the_way_to_ask_comes_from_the_agreement(minimal_scenario: Scenario) -> None:
    texts = (*TEXTS, "Thank you.", "See you.", "Bye.", "Bye now.")
    advice = await advise(minimal_scenario, [make_run(texts=texts, accepted_at=3)], pick())

    assert advice.request and advice.request.reaction.text == "Then yes."


async def test_exchanges_about_the_objection_are_offered_first(minimal_scenario: Scenario) -> None:
    texts = ("Hi.", "Lovely weather.", "Indeed.", "There is no budget.", "April?", "Then yes.")
    run = make_run(texts=texts, accepted_at=5)
    [answer] = (await advise(minimal_scenario, [run], pick(0, key="April?"))).answers

    assert answer.exchange and answer.exchange.before.text == "There is no budget."


async def test_one_exchange_does_not_answer_two_objections(minimal_scenario: Scenario) -> None:
    run = make_run()
    provider = answering(pick())

    advice = await find_advice(minimal_scenario, [run], [theme(run), theme(run)], provider)

    assert [answer.exchange is None for answer in advice.answers] == [False, True]


async def test_replies_only_come_from_conversations_that_met_the_goal(
    minimal_scenario: Scenario,
) -> None:
    missed = make_run("soft-000", success=False)
    provider = FakeProvider(lambda *_: pytest.fail("called the model"))

    [answer] = (await find_advice(minimal_scenario, [missed], [theme(missed)], provider)).answers

    assert (answer.run_ids, answer.exchange) == (["soft-000"], None)


def settled(run_id: str = "soft-000", **changes: Any) -> Run:
    """A conversation that missed the goal and ended in an acceptable compromise."""
    return make_run(run_id, success=False, compromise=True, accepted_at=3, **changes)


def accepting_less(scenario: Scenario) -> Scenario:
    least = Compromise(statement="A raise of 5% now", rule=scenario.success_rule)
    return scenario.model_copy(update={"compromise": least})


async def test_a_compromise_shows_what_to_settle_for(minimal_scenario: Scenario) -> None:
    provider = answering(pick())

    advice = await find_advice(
        accepting_less(minimal_scenario), [make_run(accepted_at=3), settled()], [], provider
    )

    assert advice.request and advice.request.said.run_id == "direct-000"
    assert advice.fallback and advice.fallback.said.run_id == "soft-000"
    assert any("A raise of 5% now" in messages[0]["content"] for messages, _ in provider.calls)


async def test_there_is_nothing_to_settle_for_without_a_compromise(
    minimal_scenario: Scenario,
) -> None:
    advice = await advise(accepting_less(minimal_scenario), [make_run(accepted_at=3)], pick())

    assert advice.fallback is None


async def test_a_reply_may_come_from_a_compromise_if_no_better_one_exists(
    minimal_scenario: Scenario,
) -> None:
    scenario = accepting_less(minimal_scenario)
    said = "It can start in May."
    less = settled(texts=(*TEXTS[:2], said, TEXTS[3]))
    # The way to settle takes the first exchange, so the objection needs one of its own.
    longer = settled(
        "soft-001",
        texts=(
            "Hi.",
            "There is no budget.",
            "It can start in April.",
            "Then maybe.",
            "Five now?",
            "Then yes.",
        ),
    )
    longer.analysis = less.analysis and less.analysis.model_copy(
        update={"agreement": Agreement(acceptance_turn=5, acceptance_quote="Then yes.")}
    )

    [alone] = (await advise(scenario, [longer], pick(1, "Five now?"), pick())).answers
    [both] = (await advise(scenario, [longer, make_run()], pick())).answers

    assert alone.exchange and alone.exchange.said.run_id == "soft-001"
    assert both.exchange and both.exchange.said.run_id == "direct-000"


async def test_quotes_come_from_the_recommended_approach(minimal_scenario: Scenario) -> None:
    longer = ("Hi Dana.", "Hi.", *TEXTS)
    runs = [
        make_run("direct-000", accepted_at=3),
        make_run("direct-001", success=False),
        make_run("soft-000", texts=longer, accepted_at=5),
        make_run("soft-001", texts=longer, accepted_at=5),
    ]

    advice = await advise(minimal_scenario, runs, pick(1), pick())

    # On its own, direct-000 is the better example, because it is shorter.
    assert advice.request and advice.request.said.run_id == "soft-000"
    [answer] = advice.answers
    assert answer.exchange and answer.exchange.said.run_id == "soft-001"


async def test_a_quote_is_borrowed_when_the_recommended_approach_has_none(
    minimal_scenario: Scenario,
) -> None:
    runs = [make_run("direct-000"), make_run("direct-001", success=False)]
    runs += [make_run(f"soft-{n:03d}", texts=("A raise?", "Yes.")) for n in range(2)]

    [answer] = (await advise(minimal_scenario, runs, pick())).answers

    assert answer.exchange and answer.exchange.said.run_id == "direct-000"


async def test_the_prompts_stay_short_enough_for_a_local_model(minimal_scenario: Scenario) -> None:
    texts = ["word " * 80] * 20
    runs = [make_run(f"direct-{n:03d}", texts=texts, accepted_at=19) for n in range(10)]
    runs += [
        make_run(f"soft-{n:03d}", texts=texts, success=False, compromise=True, accepted_at=19)
        for n in range(10)
    ]
    provider = answering("nonsense")

    await find_advice(accepting_less(minimal_scenario), runs, [theme(*runs)] * 6, provider)

    assert len(provider.calls) <= max_calls()
    first_calls = [messages for messages, _ in provider.calls if len(messages) == 2]
    assert first_calls
    assert all(sum(len(m["content"].split()) for m in call) < 2200 for call in first_calls)


def test_the_plan_opens_with_the_best_approach(minimal_scenario: Scenario) -> None:
    runs = [
        make_run("direct-000"),
        make_run("direct-001", texts=("Quick question.", *TEXTS[1:])),
        make_run("soft-000", success=False),
    ]

    plan = build_plan(minimal_scenario, runs)

    assert plan and plan.strategy == "direct"
    assert [m.text for m in plan.openings] == ["I would like a raise.", "Quick question."]


def test_openings_that_say_the_same_are_shown_once(minimal_scenario: Scenario) -> None:
    again = ("I would really like a raise.", *TEXTS[1:])
    runs = [
        make_run("direct-000"),
        make_run("direct-001", texts=again),
        make_run("direct-002", texts=("Quick question.", *TEXTS[1:])),
    ]

    plan = build_plan(minimal_scenario, runs)

    assert plan and [m.text for m in plan.openings] == ["I would like a raise.", "Quick question."]


def test_objections_with_the_same_answer_become_one(minimal_scenario: Scenario) -> None:
    def answer(concern: str, run_id: str, said: str) -> Answer:
        run = make_run(run_id, texts=(*TEXTS[:2], said, TEXTS[3]))
        return Answer(
            concern=concern, run_ids=[run_id, "both"], exchange=find_exchanges(run, "Alex")[0]
        )

    advice = Advice(
        answers=[
            answer("No budget", "direct-000", "It could start in April, after the budget round."),
            answer("Bad timing", "direct-001", "And it could start after the April budget round."),
            answer("Fairness", "direct-002", "Two colleagues left and nobody replaced them."),
            Answer(concern="Too much", run_ids=["direct-003"]),
        ]
    )

    plan = build_plan(minimal_scenario, [make_run()], advice)

    assert plan
    assert [(a.concern, a.also) for a in plan.answers] == [
        ("No budget", ["Bad timing"]),
        ("Fairness", []),
        ("Too much", []),
    ]
    assert plan.answers[0].run_ids == ["direct-000", "both", "direct-001"]
    assert advice.answers[0].also == []


def test_the_plan_aims_for_what_people_got_when_it_worked(minimal_scenario: Scenario) -> None:
    runs = [
        make_run("direct-000", raise_percent=10),
        make_run("direct-001", raise_percent=14),
        make_run("direct-002", raise_percent=0, success=False),
    ]

    plan = build_plan(minimal_scenario, runs)

    assert plan and plan.targets["raise_percent"].min == 10
    assert plan.targets["raise_percent"].max == 14


def test_there_is_no_plan_without_a_scored_conversation(minimal_scenario: Scenario) -> None:
    assert build_plan(minimal_scenario, []) is None


def test_a_plan_without_successes_still_warns(minimal_scenario: Scenario) -> None:
    plan = build_plan(minimal_scenario, [make_run(success=False)])

    assert plan
    assert (plan.strategy, plan.openings, plan.targets) == (None, [], {})


def test_conversations_that_came_to_an_end_are_the_first_examples(
    minimal_scenario: Scenario,
) -> None:
    cut_short = make_run("direct-000")
    complete = make_run("direct-001", texts=("Quick question.", *TEXTS[1:]))
    complete.ended_naturally = True

    plan = build_plan(minimal_scenario, [cut_short, complete])

    assert plan and [m.run_id for m in plan.openings] == ["direct-001", "direct-000"]


def test_only_what_you_can_change_about_yourself_is_reported(minimal_scenario: Scenario) -> None:
    varies = {"warmth": TraitRange(low=1, high=5), "patience": TraitRange(low=1, high=5)}
    alex = minimal_scenario.protagonist.model_copy(update={"traits": varies})
    dana = minimal_scenario.counterparts[0].model_copy(update={"traits": varies})
    scenario = minimal_scenario.model_copy(update={"protagonist": alex, "counterparts": [dana]})
    runs: list[Run] = []
    for n in range(40):
        run = make_run(f"direct-{n:03d}", success=n % 2 == 0)
        levels: TraitLevels = {"warmth": 5 if n % 2 == 0 else 1, "patience": 1 + 4 * (n // 20)}
        run.traits = {alex.name: levels, dana.name: levels}
        runs.append(run)

    plan = build_plan(scenario, runs)

    assert plan
    [contrast] = plan.contrasts
    assert contrast.trait == "warmth"
    assert (contrast.low_met, contrast.low_runs) == (0, 20)
    assert (contrast.high_met, contrast.high_runs) == (20, 20)


def test_a_plan_from_few_successes_says_so(minimal_scenario: Scenario) -> None:
    runs = [make_run(f"direct-{n:03d}", success=n == 0) for n in range(4)]

    rare = build_plan(minimal_scenario, runs)
    common = build_plan(minimal_scenario, runs[:2])

    assert rare and rare.caution and "1 of 4" in rare.caution
    assert common and common.caution is None


def test_compromises_decide_between_approaches_that_met_the_goal_as_often(
    minimal_scenario: Scenario,
) -> None:
    runs = [make_run("direct-000", success=False), settled("soft-000")]

    plan = build_plan(minimal_scenario, runs)

    assert plan and plan.strategy == "soft"
    assert [m.run_id for m in plan.openings] == ["soft-000"]
    assert plan.targets == {}


def test_meeting_the_goal_counts_for_more_than_compromises(minimal_scenario: Scenario) -> None:
    runs = [make_run("direct-000"), make_run("direct-001", success=False)]
    runs += [settled("soft-000"), settled("soft-001")]

    plan = build_plan(minimal_scenario, runs)

    assert plan and plan.strategy == "direct"


def test_the_caution_mentions_compromises(minimal_scenario: Scenario) -> None:
    missed = [make_run(f"direct-{n:03d}", success=False) for n in range(2, 5)]

    some = build_plan(minimal_scenario, [make_run(), settled("direct-001"), *missed])
    none = build_plan(minimal_scenario, [settled("direct-001"), *missed])

    assert some and some.caution and "1 of 5" in some.caution
    assert "Another 1 ended in a compromise" in some.caution
    assert none and none.caution and "No conversation met the goal" in none.caution
    assert "1 of 4" in none.caution
