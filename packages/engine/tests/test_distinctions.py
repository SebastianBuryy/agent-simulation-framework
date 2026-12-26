from convosim.analysis.distinctions import Distinction, find_distinctions, find_telling_moods
from convosim.models import Run, Scenario


def ended(
    strategy: str, count: int, deal: str, *, mood: str = "", success: bool = True
) -> list[Run]:
    return [
        Run(
            id=f"{strategy}-{deal}-{index}",
            strategy=strategy,
            seed=0,
            status="completed",
            success=success,
            outcome_values={"deal_type": deal, "agreed": deal == "raise"},
            moods={"Dana": mood} if mood else {},
        )
        for index in range(count)
    ]


def test_finds_a_result_that_clearly_belongs_to_one_strategy(minimal_scenario: Scenario) -> None:
    runs = [
        *ended("direct", 10, "raise"),
        *ended("direct", 20, "deferred"),
        *ended("soft", 30, "deferred"),
        *ended("slow", 30, "deferred"),
    ]
    assert Distinction(
        strategy="direct",
        outcome="deal_type",
        value="raise",
        count=10,
        runs=30,
        other_count=0,
        other_runs=60,
    ) in find_distinctions(minimal_scenario, runs)


def test_a_result_that_could_be_chance_is_left_out(minimal_scenario: Scenario) -> None:
    runs = [
        *ended("direct", 3, "raise"),
        *ended("direct", 7, "deferred"),
        *ended("soft", 1, "raise"),
        *ended("soft", 9, "deferred"),
    ]
    assert find_distinctions(minimal_scenario, runs) == []


def test_one_strategy_has_nothing_to_stand_out_from(minimal_scenario: Scenario) -> None:
    assert find_distinctions(minimal_scenario, ended("direct", 30, "raise")) == []


def with_moods(scenario: Scenario, *moods: str) -> Scenario:
    dana, *others = scenario.counterparts
    dana = dana.model_copy(update={"moods": list(moods)})
    return scenario.model_copy(update={"counterparts": [dana, *others]})


def test_a_mood_that_changed_the_odds_is_telling(minimal_scenario: Scenario) -> None:
    scenario = with_moods(minimal_scenario, "calm", "tired")
    runs = [
        *ended("direct", 28, "raise", mood="calm"),
        *ended("direct", 28, "refused", mood="tired", success=False),
    ]
    assert find_telling_moods(scenario, runs) == ["Dana"]


def test_a_mood_that_changed_nothing_is_not(minimal_scenario: Scenario) -> None:
    scenario = with_moods(minimal_scenario, "calm", "tired")
    runs = [*ended("direct", 25, "raise", mood="calm"), *ended("direct", 25, "raise", mood="tired")]
    assert find_telling_moods(scenario, runs) == []
