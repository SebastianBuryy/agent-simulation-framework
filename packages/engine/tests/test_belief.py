"""How far someone has come round, and what that makes them do. No model is involved."""

import pytest
from convosim.conversation.belief import Belief, Move, Reading


def heard(**answers: bool) -> Reading:
    return Reading.model_validate(dict.fromkeys(Reading.model_fields, False) | answers)


NOTHING = heard()
PUSH = heard(presses=True)
ASKS = heard(asks_what_is_wrong=True)
REASON = heard(understands_reason=True, answers_reason=True)
WORRY = heard(understands_worry=True, answers_worry=True)


def moves(*readings: Reading, openness: int = 3, patience: int = 3) -> list[Move]:
    belief = Belief(openness=openness, patience=patience)
    return [belief.take(reading) for reading in readings]


def test_people_start_out_against_it() -> None:
    assert moves(NOTHING) == ["object"]


def test_the_worry_comes_out_when_someone_asks() -> None:
    assert moves(ASKS, NOTHING) == ["open_up", "still_against"]


def test_unasked_the_worry_comes_out_only_after_the_reason_is_answered_twice() -> None:
    """Otherwise a good first message made people bare their soul in their first reply."""
    assert moves(REASON, REASON) == ["object", "open_up"]


@pytest.mark.parametrize("openness", [1, 2, 3, 4, 5])
def test_answering_both_wins_anyone_over(openness: int) -> None:
    assert "agree" in moves(*[REASON, WORRY] * 2, openness=openness)


def test_progress_is_remembered() -> None:
    assert moves(REASON, NOTHING, WORRY)[-1] == "agree"


def test_one_message_never_wins_anyone_over() -> None:
    everything = heard(
        understands_reason=True, answers_reason=True, understands_worry=True, answers_worry=True
    )
    assert moves(everything, openness=5) == ["object"]
    assert moves(everything, everything, openness=5)[-1] == "agree"
    assert "agree" not in moves(everything, everything, openness=1)
    assert moves(*[everything] * 3, openness=1)[-1] == "agree"


def test_stubborn_people_need_more() -> None:
    half = heard(answers_reason=True), heard(answers_worry=True)
    assert "agree" in moves(*half, openness=5)
    assert moves(*half, openness=1)[-1] != "agree"


def test_pressure_never_wins_and_sets_people_back() -> None:
    assert "agree" not in moves(*[PUSH] * 10, openness=5)
    nearly = heard(answers_reason=True), heard(answers_worry=True)
    assert moves(*nearly, openness=3)[-1] == "agree"
    assert moves(PUSH, *nearly, openness=3)[-1] != "agree"


def test_pressure_costs_something_even_with_good_facts() -> None:
    facts = heard(answers_reason=True), heard(answers_worry=True)
    pushy = heard(answers_reason=True, presses=True), heard(answers_worry=True, presses=True)
    assert moves(*facts, openness=4)[-1] == "agree"
    assert "agree" not in moves(*pushy, openness=4)


def test_listening_makes_up_for_pressure() -> None:
    facts = heard(answers_reason=True), heard(answers_worry=True)
    assert "agree" not in moves(PUSH, *facts, NOTHING)
    assert moves(PUSH, *facts, ASKS)[-1] == "agree"


def test_repeating_a_point_while_pushing_adds_nothing() -> None:
    again = heard(answers_reason=True, presses=True)
    assert "agree" not in moves(*[again] * 8, openness=4, patience=5)


def test_people_leave_when_nothing_new_comes() -> None:
    assert moves(*[NOTHING] * 3, patience=1)[-1] == "leave"
    assert "leave" not in moves(*[NOTHING] * 3, patience=5)


def test_people_who_were_nearly_won_over_offer_a_part_before_they_leave() -> None:
    close = heard(understands_worry=True)
    assert moves(REASON, close, *[NOTHING] * 4, patience=1)[2:] == [
        "object",
        "offer_a_part",
        "leave",
        "leave",
    ]


def test_a_yes_is_kept() -> None:
    belief = Belief(openness=3, patience=3)
    belief.take(REASON)
    assert belief.take(WORRY) == "agree"
    assert belief.has_agreed
    assert belief.take(None) == "keep_to_it"


def test_time_running_out_forces_an_answer() -> None:
    assert Belief(openness=3, patience=5).take(NOTHING, is_last_chance=True) == "leave"


def test_someone_with_a_reason_but_no_worry_can_be_won_over() -> None:
    belief = Belief(openness=1, patience=3, has_worry=False)
    assert belief.take(REASON) != "agree"
    assert belief.take(REASON) == "agree"
