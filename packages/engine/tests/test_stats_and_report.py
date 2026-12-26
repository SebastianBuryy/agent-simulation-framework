import random

import pytest
from convosim.analysis.report import Report, build_report
from convosim.analysis.stats import differs_clearly, summarise_numeric, wilson_interval
from convosim.models import Run, RunAnalysis, Scenario, TurningPoint, Usage
from convosim.models.run import RunStatus


def make_run(
    strategy: str,
    *,
    success: bool | None = True,
    status: RunStatus = "completed",
    outcomes: dict[str, bool | float | str | None] | None = None,
    objections: tuple[str, ...] = (),
    reason: str | None = None,
    usage: Usage | None = None,
) -> Run:
    point = TurningPoint(turn_index=0, reason=reason) if reason else None
    return Run(
        id="r",
        strategy=strategy,
        seed=0,
        status=status,
        outcome_values=outcomes or {},
        success=success,
        analysis=RunAnalysis(turning_point=point, objections=list(objections)),
        usage=usage or Usage(),
    )


def batch(strategy: str, successes: int, total: int) -> list[Run]:
    return [make_run(strategy, success=index < successes) for index in range(total)]


def test_wilson_7_of_10() -> None:
    assert wilson_interval(7, 10) == pytest.approx((0.39675, 0.89219), abs=1e-4)


def test_wilson_0_of_10() -> None:
    assert wilson_interval(0, 10) == pytest.approx((0.0, 0.27754), abs=1e-4)


def test_wilson_n0() -> None:
    assert wilson_interval(0, 0) == (0.0, 1.0)


def test_wilson_stays_within_unit_range() -> None:
    low, high = wilson_interval(10, 10)
    assert 0.0 <= low <= high <= 1.0


def test_a_difference_can_be_clear_although_the_intervals_overlap() -> None:
    assert wilson_interval(20, 50)[1] > wilson_interval(33, 50)[0]
    assert differs_clearly((33, 50), (20, 50))
    assert differs_clearly((20, 50), (33, 50))


def test_a_small_difference_is_not_clear() -> None:
    assert not differs_clearly((6, 10), (5, 10))
    assert not differs_clearly((5, 10), (5, 10))


def test_more_comparisons_need_a_larger_difference() -> None:
    assert not differs_clearly((33, 50), (20, 50), comparisons=3)
    assert differs_clearly((40, 50), (20, 50), comparisons=3)


def test_looking_again_after_every_addition_rarely_finds_a_false_difference() -> None:
    rng = random.Random(1)
    simulations = 1000
    false_claims = 0
    for _ in range(simulations):
        a, b = ([rng.random() < 0.5 for _ in range(100)] for _ in range(2))
        looks = (5, 10, 25, 50, 75, 100)
        false_claims += any(differs_clearly((sum(a[:n]), n), (sum(b[:n]), n)) for n in looks)
    assert false_claims / simulations < 0.1


def test_nothing_differs_clearly_from_no_runs() -> None:
    assert not differs_clearly((10, 10), (0, 0))


def test_summarise_numeric() -> None:
    summary = summarise_numeric([1, 2, 3, 4, 5])

    assert summary is not None
    assert (summary.n, summary.median, summary.q1, summary.q3) == (5, 3, 2, 4)
    assert (summary.min, summary.max) == (1, 5)
    assert summary.values == [1, 2, 3, 4, 5]


def test_summarise_single() -> None:
    summary = summarise_numeric([7])

    assert summary is not None
    assert summary.q1 == summary.median == summary.q3 == 7


def test_summarise_empty() -> None:
    assert summarise_numeric([]) is None


def test_report_counts_and_sorting(minimal_scenario: Scenario) -> None:
    runs = [
        *batch("soft", 2, 10),
        make_run("soft", success=None, status="extraction_failed"),
        *batch("direct", 7, 10),
    ]

    report = build_report(minimal_scenario, runs)

    assert [s.strategy for s in report.strategies] == ["direct", "soft"]
    direct, soft = report.strategies
    assert direct.success_rate == pytest.approx(0.7)
    assert direct.interval == pytest.approx((0.39675, 0.89219), abs=1e-4)
    assert (soft.runs_total, soft.runs_scored, soft.successes) == (11, 10, 2)
    assert soft.status_counts == {"completed": 10, "extraction_failed": 1}
    assert report.scenario_title == minimal_scenario.title


def test_unscored_strategy_sorts_last(minimal_scenario: Scenario) -> None:
    runs = [make_run("soft", success=None, status="failed"), *batch("direct", 1, 2)]

    report = build_report(minimal_scenario, runs)

    assert [s.strategy for s in report.strategies] == ["direct", "soft"]
    assert report.strategies[1].success_rate is None
    assert report.strategies[1].interval == (0.0, 1.0)


def test_report_numeric_and_categorical(minimal_scenario: Scenario) -> None:
    runs = [
        make_run(
            "direct",
            outcomes={"agreed": True, "raise_percent": 8, "deal_type": "raise", "notes": "a"},
        ),
        make_run(
            "direct",
            outcomes={"agreed": False, "raise_percent": 4, "deal_type": "raise", "notes": None},
        ),
        make_run(
            "direct",
            outcomes={"agreed": True, "raise_percent": None, "deal_type": "refused"},
        ),
    ]

    strategy = build_report(minimal_scenario, runs).strategies[0]

    summary = strategy.numeric["raise_percent"]
    assert (summary.n, summary.median, summary.values) == (2, 6, [8, 4])
    assert strategy.categorical["deal_type"] == {"raise": 2, "refused": 1}
    assert strategy.categorical["agreed"] == {"true": 2, "false": 1}
    assert "notes" not in strategy.categorical


def test_unscored_runs_excluded_from_distributions(minimal_scenario: Scenario) -> None:
    runs = [
        make_run("direct", outcomes={"raise_percent": 8}),
        make_run("direct", success=None, status="extraction_failed", outcomes={"raise_percent": 1}),
    ]

    strategy = build_report(minimal_scenario, runs).strategies[0]

    assert strategy.numeric["raise_percent"].values == [8]


def test_top_objections_counted_case_insensitively(minimal_scenario: Scenario) -> None:
    runs = [make_run("direct", objections=("Budget is frozen.",)) for _ in range(3)]
    runs.append(make_run("direct", objections=("budget is frozen",)))
    runs.append(make_run("direct", objections=("Too early",)))

    strategy = build_report(minimal_scenario, runs).strategies[0]

    assert strategy.top_objections == [("Budget is frozen.", 4), ("Too early", 1)]


def test_top_objections_capped_and_ties_alphabetical(minimal_scenario: Scenario) -> None:
    names = ("f", "e", "d", "c", "b", "a")
    runs = [make_run("direct", objections=names)]

    strategy = build_report(minimal_scenario, runs).strategies[0]

    assert [name for name, _ in strategy.top_objections] == ["a", "b", "c", "d", "e"]


def test_failure_points_unique_and_from_failed_runs(minimal_scenario: Scenario) -> None:
    runs = [
        make_run("direct", success=False, reason="Budget came up"),
        make_run("direct", success=False, reason="Budget came up"),
        make_run("direct", success=False, reason="Dana stalled"),
        make_run("direct", success=True, reason="Deal closed"),
    ]

    strategy = build_report(minimal_scenario, runs).strategies[0]

    assert strategy.failure_points == ["Budget came up", "Dana stalled"]


def test_comparison_note_opens_with_the_best_and_says_when_its_lead_is_unclear(
    minimal_scenario: Scenario,
) -> None:
    runs = [*batch("direct", 6, 10), *batch("soft", 5, 10)]
    assert build_report(minimal_scenario, runs).comparison_note == (
        "direct did best in simulation: it met the goal in 6 of 10 conversations. "
        "That is not clearly different from soft (5 of 10). Run more to separate them."
    )


def test_comparison_note_clear(minimal_scenario: Scenario) -> None:
    runs = [*batch("direct", 95, 100), *batch("soft", 10, 100), *batch("vague", 5, 100)]
    assert build_report(minimal_scenario, runs).comparison_note == (
        "direct did best in simulation: it met the goal in 95 of 100 conversations. "
        "It was clearly better than soft (10 of 100) and vague (5 of 100)."
    )


def test_comparison_note_reports_a_clear_loser_behind_a_close_second(
    minimal_scenario: Scenario,
) -> None:
    runs = [*batch("direct", 16, 20), *batch("soft", 15, 20), *batch("vague", 1, 20)]
    assert build_report(minimal_scenario, runs).comparison_note == (
        "direct did best in simulation: it met the goal in 16 of 20 conversations. "
        "That is not clearly different from soft (15 of 20). Run more to separate them. "
        "It was clearly better than vague (1 of 20)."
    )


def test_comparison_note_does_not_ask_for_more_than_the_limit(minimal_scenario: Scenario) -> None:
    runs = [*batch("direct", 60, 100), *batch("soft", 58, 100)]
    assert build_report(minimal_scenario, runs).comparison_note.endswith("soft (58 of 100).")


def test_comparison_note_does_not_name_a_best_among_equals(minimal_scenario: Scenario) -> None:
    runs = [*batch("direct", 5, 10), *batch("soft", 5, 10)]
    assert build_report(minimal_scenario, runs).comparison_note == (
        "No approach did best in simulation: direct (5 of 10) and soft (5 of 10) came out level, "
        "so they are not clearly different. Run more to separate them."
    )


def test_comparison_note_when_nothing_worked(minimal_scenario: Scenario) -> None:
    runs = [*batch("direct", 0, 10), *batch("soft", 0, 10)]
    assert build_report(minimal_scenario, runs).comparison_note == (
        "No approach met the goal in simulation, so none can be recommended over another."
    )


def test_comparison_note_needs_two_scored_strategies(minimal_scenario: Scenario) -> None:
    runs = [*batch("direct", 3, 5), make_run("soft", success=None, status="failed")]

    assert build_report(minimal_scenario, runs).comparison_note == ""


def test_usage_summed(minimal_scenario: Scenario) -> None:
    runs = [
        make_run("direct", usage=Usage(calls=2, input_tokens=10, output_tokens=5, cost_usd=0.5)),
        make_run("soft", usage=Usage(calls=3, input_tokens=20, output_tokens=7, cost_usd=0.25)),
    ]

    usage = build_report(minimal_scenario, runs).usage

    assert usage == Usage(calls=5, input_tokens=30, output_tokens=12, cost_usd=0.75)


def test_disclaimer_present(minimal_scenario: Scenario) -> None:
    report = build_report(minimal_scenario, [])

    assert isinstance(report, Report)
    assert report.disclaimer == (
        "Results are from simulated conversations, not predictions of real outcomes."
    )
    assert report.strategies == []
