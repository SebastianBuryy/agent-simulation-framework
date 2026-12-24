import json
from collections.abc import Sequence

import pytest
from convosim.analysis.game_plan import Advice, build_plan, find_advice, max_calls
from convosim.analysis.themes import ObjectionTheme
from convosim.models import Agreement, Run, RunAnalysis, Scenario, Turn
from convosim.models.traits import TraitRange
from convosim.providers.fake import FakeProvider

TEXTS = ("I would like a raise.", "There is no budget.", "It can start in April.", "Then yes.")


def make_run(
    run_id: str = "direct-000",
    *,
    success: bool = True,
    texts: Sequence[str] = TEXTS,
    accepted_at: int | None = 3,
    raise_percent: float = 12,
) -> Run:
    speakers = ("Alex", "Dana")
    turns = [Turn(index=i, speaker=speakers[i % 2], text=text) for i, text in enumerate(texts)]
    agreement = (
        Agreement(acceptance_turn=accepted_at, acceptance_quote=texts[accepted_at])
        if success and accepted_at is not None
        else None
    )
    return Run(
        id=run_id,
        strategy=run_id.rsplit("-", 1)[0],
        seed=0,
        status="completed",
        success=success,
        turns=turns,
        outcome_values={"raise_percent": raise_percent},
        analysis=RunAnalysis(turning_point=None, objections=["No budget"], agreement=agreement),
    )


def theme(*runs: Run) -> ObjectionTheme:
    return ObjectionTheme(label="No budget", run_ids=[r.id for r in runs], examples=["No budget"])


def pick(exchange: int = 0, reaction: str = "softer", key: str = "start in April") -> str:
    return json.dumps({"exchange": exchange, "reaction": reaction, "key": key})


async def advise(scenario: Scenario, runs: list[Run], *replies: str) -> Advice:
    queue = list(replies)
    provider = FakeProvider(lambda *_: queue.pop(0) if len(queue) > 1 else queue[0])
    return await find_advice(scenario, runs, [theme(*runs)], provider)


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


@pytest.mark.parametrize("reaction", ["same", "harder"])
async def test_a_reply_that_did_not_help_is_not_recommended(
    minimal_scenario: Scenario, reaction: str
) -> None:
    [answer] = (await advise(minimal_scenario, [make_run()], pick(0, reaction))).answers

    assert answer.exchange is None


async def test_the_key_sentence_must_be_your_own(minimal_scenario: Scenario) -> None:
    replies = [pick(key="There is no budget."), pick(key="It can start in April.")]

    [answer] = (await advise(minimal_scenario, [make_run()], *replies)).answers

    assert answer.exchange and answer.exchange.key == "It can start in April."


async def test_an_objection_without_a_usable_pick_is_still_listed(
    minimal_scenario: Scenario,
) -> None:
    advice = await advise(minimal_scenario, [make_run()], pick(7))

    assert [(a.concern, a.exchange) for a in advice.answers] == [("No budget", None)]
    assert advice.request is None


async def test_the_way_to_ask_comes_from_the_agreement(minimal_scenario: Scenario) -> None:
    texts = (*TEXTS, "Thank you.", "See you.", "Bye.", "Bye now.")
    advice = await advise(minimal_scenario, [make_run(texts=texts)], pick())

    assert advice.request and advice.request.reaction.text == "Then yes."


async def test_exchanges_about_the_objection_are_offered_first(minimal_scenario: Scenario) -> None:
    texts = ("Hi.", "Lovely weather.", "Indeed.", "There is no budget.", "April?", "Then yes.")
    run = make_run(texts=texts, accepted_at=5)
    [answer] = (await advise(minimal_scenario, [run], pick(0, key="April?"))).answers

    assert answer.exchange and answer.exchange.before.text == "There is no budget."


async def test_one_exchange_does_not_answer_two_objections(minimal_scenario: Scenario) -> None:
    run = make_run()
    provider = FakeProvider(lambda *_: pick())

    advice = await find_advice(minimal_scenario, [run], [theme(run), theme(run)], provider)

    assert [answer.exchange is None for answer in advice.answers] == [False, True]


async def test_replies_only_come_from_conversations_that_met_the_goal(
    minimal_scenario: Scenario,
) -> None:
    missed = make_run("soft-000", success=False)
    provider = FakeProvider(lambda *_: pytest.fail("called the model"))

    [answer] = (await find_advice(minimal_scenario, [missed], [theme(missed)], provider)).answers

    assert (answer.run_ids, answer.exchange) == (["soft-000"], None)


async def test_the_prompts_stay_short_enough_for_a_local_model(minimal_scenario: Scenario) -> None:
    texts = ["word " * 80] * 20
    runs = [make_run(f"direct-{n:03d}", texts=texts, accepted_at=19) for n in range(10)]
    runs += [make_run(f"soft-{n:03d}", texts=texts, success=False) for n in range(10)]
    provider = FakeProvider(lambda *_: "nonsense")

    await find_advice(minimal_scenario, runs, [theme(*runs)] * 6, provider)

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
    cut_short, complete = make_run("direct-000"), make_run("direct-001")
    complete.ended_naturally = True

    plan = build_plan(minimal_scenario, [cut_short, complete])

    assert plan and [m.run_id for m in plan.openings] == ["direct-001", "direct-000"]


def test_only_a_clear_difference_between_traits_is_reported(minimal_scenario: Scenario) -> None:
    varies = {"warmth": TraitRange(low=1, high=5), "patience": TraitRange(low=1, high=5)}
    dana = minimal_scenario.counterparts[0].model_copy(update={"traits": varies})
    scenario = minimal_scenario.model_copy(update={"counterparts": [dana]})
    runs: list[Run] = []
    for n in range(40):
        run = make_run(f"direct-{n:03d}", success=n % 2 == 0)
        run.traits = {dana.name: {"warmth": 5 if n % 2 == 0 else 1, "patience": 1 + 4 * (n // 20)}}
        runs.append(run)

    plan = build_plan(scenario, runs)

    assert plan
    [contrast] = plan.contrasts
    assert (contrast.person, contrast.trait) == (dana.name, "warmth")
    assert (contrast.low_met, contrast.low_runs) == (0, 20)
    assert (contrast.high_met, contrast.high_runs) == (20, 20)
