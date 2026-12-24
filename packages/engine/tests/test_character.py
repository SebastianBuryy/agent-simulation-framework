import pytest
from convosim.conversation.character import describe_character, pick_moods, pick_traits
from convosim.conversation.prompts import build_participant_messages
from convosim.models import TRAITS, Persona, Scenario, TraitRange
from convosim.providers.fake import FakeProvider
from convosim.scenario_io import resolve_parameters
from convosim.simulation import run_simulation
from pydantic import ValidationError


@pytest.fixture
def scenario(minimal_scenario: Scenario) -> Scenario:
    first, *rest = minimal_scenario.counterparts
    traits = {"warmth": TraitRange(low=1, high=5), "patience": TraitRange(low=2, high=2)}
    person = first.model_copy(update={"traits": traits, "moods": ["calm", "tired", "rushed"]})
    return minimal_scenario.model_copy(update={"counterparts": [person, *rest]})


def name(scenario: Scenario) -> str:
    return scenario.counterparts[0].name


def edit(scenario: Scenario, index: int, **changes: object) -> Scenario:
    people = list(scenario.counterparts)
    people[index] = people[index].model_copy(update=changes)
    return scenario.model_copy(update={"counterparts": people})


def test_a_seed_always_brings_the_same_person(scenario: Scenario) -> None:
    assert pick_traits(scenario, 7) == pick_traits(scenario, 7)


def test_levels_cover_the_range_and_stay_inside_it(scenario: Scenario) -> None:
    drawn = [pick_traits(scenario, seed)[name(scenario)] for seed in range(100)]
    assert {levels.get("warmth") for levels in drawn} == {1, 2, 3, 4, 5}
    assert {levels.get("patience") for levels in drawn} == {2}


def test_traits_do_not_change_the_moods(scenario: Scenario, minimal_scenario: Scenario) -> None:
    plain = scenario.model_copy(
        update={
            "counterparts": [c.model_copy(update={"traits": {}}) for c in scenario.counterparts]
        }
    )
    assert [pick_moods(plain, s) for s in range(9)] == [pick_moods(scenario, s) for s in range(9)]
    assert pick_traits(minimal_scenario, 1) == {}


@pytest.mark.parametrize("start", range(0, 40, 5))
def test_five_runs_in_a_row_meet_every_side_of_a_person(scenario: Scenario, start: int) -> None:
    # Approaches take their seeds in a row, and the web app plays five runs of each.
    runs = range(start, start + 5)
    moods = [pick_moods(scenario, seed)[name(scenario)] for seed in runs]
    warmth = [pick_traits(scenario, seed)[name(scenario)].get("warmth") for seed in runs]
    assert set(moods) == {"calm", "tired", "rushed"}
    assert set(warmth) == {1, 2, 3, 4, 5}


def test_traits_do_not_move_together(scenario: Scenario) -> None:
    every_level = {trait: TraitRange(low=1, high=5) for trait in TRAITS}
    scenario = edit(scenario, 0, traits=every_level)
    drawn = [pick_traits(scenario, seed)[name(scenario)] for seed in range(500)]
    assert len({(levels.get("warmth"), levels.get("openness")) for levels in drawn}) == 25


def test_an_edit_to_one_person_changes_nobody_else(scenario: Scenario) -> None:
    second = scenario.counterparts[0].model_copy(update={"name": "Ada"})
    before = scenario.model_copy(update={"counterparts": [scenario.counterparts[0], second]})
    after = edit(
        before,
        0,
        name="Dan",
        moods=["calm", "tired", "rushed", "ill"],
        traits={"warmth": TraitRange(low=1, high=2), "patience": TraitRange(low=1, high=5)},
    )
    for seed in range(50):
        assert pick_traits(after, seed)["Ada"] == pick_traits(before, seed)["Ada"]
        assert pick_moods(after, seed)["Ada"] == pick_moods(before, seed)["Ada"]


def test_a_blank_line_among_the_moods_is_not_a_mood(scenario: Scenario) -> None:
    # The editor saves one mood per line, so an empty last line arrives as an empty mood.
    moods = {pick_moods(edit(scenario, 0, moods=["tired", " ", ""]), s)["Dana"] for s in range(20)}
    assert moods == {"tired"}
    assert pick_moods(edit(scenario, 0, moods=[""]), 1).get("Dana") is None


def test_only_what_stands_out_is_described() -> None:
    assert describe_character({"warmth": 3, "patience": 3}) == ""
    text = describe_character({"directness": 5, "patience": 1, "warmth": 3})
    assert "short-tempered" in text and "blunt" in text and "warm" not in text


def test_the_person_is_told_about_their_character(scenario: Scenario) -> None:
    person = scenario.counterparts[0]
    system = build_participant_messages(
        scenario, person, strategy=None, mood=None, character="You are blunt.", transcript=[]
    )[0]["content"]
    assert "Your character: You are blunt." in system


def test_a_range_must_be_in_order_and_on_the_scale() -> None:
    for low, high in ((4, 2), (0, 3), (3, 6)):
        with pytest.raises(ValidationError):
            TraitRange(low=low, high=high)
    with pytest.raises(ValidationError):
        Persona.model_validate(
            {
                "name": "Ann",
                "role": "Boss",
                "public_profile": "",
                "private_brief": "",
                "traits": {"height": {"low": 1, "high": 2}},
            }
        )


async def test_every_run_records_who_turned_up(scenario: Scenario) -> None:
    scenario = resolve_parameters(scenario, {})
    result = await run_simulation(scenario, FakeProvider(), runs_per_strategy=3)
    for run in result.runs:
        assert run.traits == pick_traits(scenario, run.seed)
