"""Percentages that code works out from the figure people named."""

import json
from typing import Any

import pytest
from convosim.analysis.judge import judge_schema
from convosim.analysis.judge_prompts import build_judge_messages
from convosim.models import OutcomeSpec, Parameter, Scenario
from convosim.outcomes import OutcomeValidationError, validate_outcome_values
from convosim.providers.fake import FakeProvider
from convosim.scenario_io import resolve_parameters
from convosim.templates import load_template
from pydantic import ValidationError

RAISE = OutcomeSpec(
    name="pay_rise",
    description="The raise.",
    type="number",
    percent_above="salary",
    min=0,
    max=100,
)


def convert(value: object, salary: float = 70000) -> object:
    return validate_outcome_values([RAISE], {"pay_rise": value}, {"salary": salary})["pay_rise"]


@pytest.mark.parametrize(
    ("figure", "kind", "expected"),
    [
        (77600, "new_total", 10.86),
        (78400, "new_total", 12),
        (8400, "increase", 12),
        (12, "percent", 12),
        ("£80,500", "new_total", 15),
    ],
)
def test_the_percentage_is_calculated(figure: object, kind: str, expected: float) -> None:
    assert convert({"figure": figure, "kind": kind}) == expected


def test_a_target_met_exactly_is_not_lost_to_rounding() -> None:
    for percent in range(1, 101):
        for salary in (31700, 70000, 83300):
            total = salary * (100 + percent) / 100
            assert convert({"figure": total, "kind": "new_total"}, salary) == percent


def test_no_figure_is_no_value() -> None:
    assert convert(None) is None


@pytest.mark.parametrize(
    "value",
    [
        10.86,
        {"figure": 77600},
        {"figure": None, "kind": "percent"},
        {"figure": 77600, "kind": "salary"},
        {"figure": 77600, "kind": "percent"},
        {"figure": 7600, "kind": "new_total"},
    ],
)
def test_an_unusable_figure_is_sent_back_with_a_reason(value: object) -> None:
    with pytest.raises(OutcomeValidationError, match="pay_rise"):
        convert(value)


def with_outcome(scenario: Scenario, parameter: Parameter, outcome: OutcomeSpec) -> dict[str, Any]:
    data = scenario.model_dump()
    data["parameters"].append(parameter.model_dump())
    data["outcomes"].append(outcome.model_dump())
    return data


def test_the_base_must_be_a_positive_number_parameter(minimal_scenario: Scenario) -> None:
    good = Parameter(name="salary", label="Salary", type="number", default=70000, min=1)
    Scenario.model_validate(with_outcome(minimal_scenario, good, RAISE))
    unbounded = good.model_copy(update={"min": None})
    text = Parameter(name="salary", label="Salary", type="text", default="a lot")
    other = good.model_copy(update={"name": "bonus"})
    for bad in (unbounded, text, other):
        with pytest.raises(ValidationError, match="percent_above"):
            Scenario.model_validate(with_outcome(minimal_scenario, bad, RAISE))


def test_only_numbers_can_be_a_percentage() -> None:
    with pytest.raises(ValidationError, match="percent_above"):
        OutcomeSpec(name="tone", description="Tone.", type="text", percent_above="salary")


def test_the_judge_is_asked_for_the_figure_and_not_the_sum() -> None:
    scenario = resolve_parameters(load_template("salary_negotiation"), {})
    schema = judge_schema(scenario)["properties"]["outcomes"]["properties"]["final_raise_percent"]
    assert set(schema["properties"]) == {"figure", "kind"}
    assert schema["type"] == "object"
    assert "Do not calculate" in build_judge_messages(scenario, [])[0]["content"]


async def test_the_fake_judge_gives_a_usable_figure() -> None:
    scenario = resolve_parameters(load_template("salary_negotiation"), {})
    completion = await FakeProvider().complete(
        build_judge_messages(scenario, []), json_schema=judge_schema(scenario)
    )
    raw = json.loads(completion.text)["outcomes"]
    values = validate_outcome_values(scenario.outcomes, raw, scenario.parameter_values)
    assert isinstance(values["final_raise_percent"], int | float)
