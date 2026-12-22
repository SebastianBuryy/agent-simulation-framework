from pathlib import Path

import pytest
from convosim.models import Parameter, Scenario
from convosim.scenario_io import (
    ScenarioError,
    is_resolved,
    load_scenario,
    parse_param_value,
    resolve_parameters,
    scenario_from_yaml,
    scenario_to_yaml,
)


def _number(name: str = "target") -> Parameter:
    return Parameter(name=name, label="L", type="number", default=10, min=0, max=100)


def test_yaml_round_trip(minimal_scenario: Scenario) -> None:
    assert scenario_from_yaml(scenario_to_yaml(minimal_scenario)) == minimal_scenario


def test_load_scenario_reads_file(minimal_scenario: Scenario, tmp_path: Path) -> None:
    path = tmp_path / "s.yaml"
    path.write_text(scenario_to_yaml(minimal_scenario), encoding="utf-8")
    assert load_scenario(path) == minimal_scenario


def test_load_scenario_error_names_path(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text("id: x\n", encoding="utf-8")
    with pytest.raises(ScenarioError, match=r"bad\.yaml"):
        load_scenario(path)


def test_invalid_yaml_raises_scenario_error() -> None:
    with pytest.raises(ScenarioError):
        scenario_from_yaml("a: [unclosed")


def test_resolve_substitutes_placeholders(minimal_scenario: Scenario) -> None:
    resolved = resolve_parameters(minimal_scenario, {"target": 15})
    assert resolved.situation == "Alex asks Dana for a 15% raise."
    assert resolved.protagonist.public_profile == "Senior engineer who wants a 15% raise."
    assert resolved.protagonist.private_brief == "You will accept nothing below 15%."
    assert resolved.strategies[0].instructions == "State the 15% ask up front."
    assert resolved.parameter_values == {"target": 15.0}


def test_resolve_substitutes_moods(minimal_scenario: Scenario) -> None:
    protagonist = minimal_scenario.protagonist.model_copy(update={"moods": ["wants {{target}}%"]})
    scenario = minimal_scenario.model_copy(update={"protagonist": protagonist})
    assert resolve_parameters(scenario, {}).protagonist.moods == ["wants 10%"]


def test_resolve_renders_fractions(minimal_scenario: Scenario) -> None:
    resolved = resolve_parameters(minimal_scenario, {"target": 7.5})
    assert "7.5%" in resolved.situation


def test_resolve_uses_defaults(minimal_scenario: Scenario) -> None:
    assert resolve_parameters(minimal_scenario, {}).parameter_values == {"target": 10.0}


def test_resolve_unknown_placeholder_raises(minimal_scenario: Scenario) -> None:
    broken = minimal_scenario.model_copy(update={"situation": "Ask for {{nope}}."})
    with pytest.raises(ScenarioError, match="nope"):
        resolve_parameters(broken, {})


def test_resolve_unknown_param_name_raises(minimal_scenario: Scenario) -> None:
    with pytest.raises(ScenarioError, match="bogus"):
        resolve_parameters(minimal_scenario, {"bogus": 1})


def test_resolve_rejects_out_of_range_value(minimal_scenario: Scenario) -> None:
    with pytest.raises(ScenarioError, match="100"):
        resolve_parameters(minimal_scenario, {"target": 150})


def test_parse_param_value_number() -> None:
    param = Parameter(name="current_salary", label="Salary", type="number", default=0)
    assert parse_param_value(param, "70000") == 70000.0
    assert parse_param_value(param, "70,000") == 70000.0
    with pytest.raises(ScenarioError, match="current_salary") as exc:
        parse_param_value(param, "70k")
    assert "number" in str(exc.value)


def test_parse_param_value_range() -> None:
    with pytest.raises(ScenarioError, match="100"):
        parse_param_value(_number(), "150")


def test_parse_param_value_text() -> None:
    param = Parameter(name="company", label="Company", type="text", default="Acme")
    assert parse_param_value(param, "  Initech ") == "Initech"


def test_parse_param_value_choice() -> None:
    param = Parameter(
        name="tone", label="Tone", type="choice", default="Kind", choices=["Kind", "Firm"]
    )
    assert parse_param_value(param, "firm") == "Firm"
    with pytest.raises(ScenarioError, match="Kind, Firm"):
        parse_param_value(param, "rude")


@pytest.mark.parametrize("raw", ["nan", "inf", "-inf", "Infinity"])
def test_parse_param_value_rejects_non_finite(raw: str) -> None:
    param = Parameter(name="current_salary", label="Salary", type="number", default=0)
    with pytest.raises(ScenarioError, match=r"current_salary.*finite"):
        parse_param_value(param, raw)


def test_outcome_descriptions_are_resolved(minimal_scenario: Scenario) -> None:
    outcomes = [
        o.model_copy(update={"description": "A raise of {{target}}% or more."})
        for o in minimal_scenario.outcomes
    ]
    scenario = minimal_scenario.model_copy(update={"outcomes": outcomes})

    assert not is_resolved(scenario)
    resolved = resolve_parameters(scenario, {"target": 12})
    assert resolved.outcomes[0].description == "A raise of 12% or more."
    assert is_resolved(resolved)
