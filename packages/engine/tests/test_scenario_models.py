import pytest
from convosim.models import (
    Condition,
    OutcomeSpec,
    Parameter,
    ParamRef,
    Persona,
    Scenario,
    SuccessRule,
)
from pydantic import ValidationError


def _with(scenario: Scenario, **update: object) -> Scenario:
    """Rebuilds the scenario with fields replaced, so validators run again."""
    return Scenario.model_validate({**scenario.model_dump(), **update})


def _persona(name: str, joins_at_turn: int = 0) -> Persona:
    return Persona(
        name=name,
        role="Role",
        public_profile="Profile",
        private_brief="Brief",
        joins_at_turn=joins_at_turn,
    )


def test_minimal_scenario_valid(minimal_scenario: Scenario) -> None:
    assert [p.name for p in minimal_scenario.participants()] == ["Alex", "Dana", "Priya"]


def test_duplicate_persona_names_rejected(minimal_scenario: Scenario) -> None:
    with pytest.raises(ValidationError, match="unique"):
        _with(minimal_scenario, counterparts=[_persona("Dana"), _persona("dana")])


def test_reserved_persona_name_rejected(minimal_scenario: Scenario) -> None:
    with pytest.raises(ValidationError, match="reserved"):
        _with(minimal_scenario, counterparts=[_persona("System")])


def test_protagonist_must_join_at_turn_zero(minimal_scenario: Scenario) -> None:
    late = _persona("Alex", joins_at_turn=2)
    with pytest.raises(ValidationError, match="protagonist"):
        _with(minimal_scenario, protagonist=late)


def test_some_counterpart_must_join_at_turn_zero(minimal_scenario: Scenario) -> None:
    with pytest.raises(ValidationError, match="turn 0"):
        _with(minimal_scenario, counterparts=[_persona("Dana", joins_at_turn=3)])


def test_rule_on_text_outcome_rejected(minimal_scenario: Scenario) -> None:
    rule = SuccessRule(all_of=[Condition(outcome="notes", op="==", value="ok")])
    with pytest.raises(ValidationError, match="text outcome"):
        _with(minimal_scenario, success_rule=rule)


def test_rule_unknown_outcome_rejected(minimal_scenario: Scenario) -> None:
    rule = SuccessRule(all_of=[Condition(outcome="missing", op="==", value=True)])
    with pytest.raises(ValidationError, match="missing"):
        _with(minimal_scenario, success_rule=rule)


def test_rule_unknown_param_rejected(minimal_scenario: Scenario) -> None:
    rule = SuccessRule(
        all_of=[Condition(outcome="raise_percent", op=">=", value=ParamRef(param="ghost"))]
    )
    with pytest.raises(ValidationError, match="ghost"):
        _with(minimal_scenario, success_rule=rule)


def test_ordering_op_on_category_rejected(minimal_scenario: Scenario) -> None:
    rule = SuccessRule(all_of=[Condition(outcome="deal_type", op=">", value=1)])
    with pytest.raises(ValidationError, match="number outcome"):
        _with(minimal_scenario, success_rule=rule)


def test_in_operator_requires_list(minimal_scenario: Scenario) -> None:
    rule = SuccessRule(all_of=[Condition(outcome="deal_type", op="in", value="raise")])
    with pytest.raises(ValidationError, match="list"):
        _with(minimal_scenario, success_rule=rule)


def test_condition_value_keeps_bool_distinct() -> None:
    flag = Condition(outcome="agreed", op="==", value=True)
    number = Condition(outcome="raise_percent", op="==", value=1)
    assert isinstance(flag.value, bool)
    assert flag.value is True
    assert not isinstance(number.value, bool)
    assert isinstance(number.value, float)
    assert number.value == 1.0


def test_success_rule_requires_exactly_one_list() -> None:
    cond = Condition(outcome="agreed", op="==", value=True)
    with pytest.raises(ValidationError, match="exactly one"):
        SuccessRule()
    with pytest.raises(ValidationError, match="exactly one"):
        SuccessRule(all_of=[cond], any_of=[cond])


def test_too_many_strategies_rejected(minimal_scenario: Scenario) -> None:
    strategies = [{"name": f"s{i}", "instructions": "x"} for i in range(5)]
    with pytest.raises(ValidationError):
        _with(minimal_scenario, strategies=strategies)


def test_duplicate_strategy_names_rejected(minimal_scenario: Scenario) -> None:
    strategies = [{"name": "same", "instructions": "x"}] * 2
    with pytest.raises(ValidationError, match="strategy names"):
        _with(minimal_scenario, strategies=strategies)


def test_choice_param_default_must_be_choice() -> None:
    with pytest.raises(ValidationError, match="one of the choices"):
        Parameter(name="tone", label="Tone", type="choice", default="rude", choices=["kind"])


def test_number_param_default_must_be_in_range() -> None:
    with pytest.raises(ValidationError, match="above max"):
        Parameter(name="pct", label="Pct", type="number", default=5, max=3)


@pytest.mark.parametrize(
    ("kind", "categories", "values"),
    [
        ("category", ["raise", "refused"], ["maybe"]),
        ("boolean", None, [0.5]),
        ("number", None, ["none"]),
        ("boolean", None, []),
    ],
)
def test_without_agreement_values_must_fit_the_outcome(
    kind: str, categories: list[str] | None, values: list[object]
) -> None:
    with pytest.raises(ValidationError, match="without_agreement"):
        OutcomeSpec.model_validate(
            {
                "name": "result_kind",
                "description": "d",
                "type": kind,
                "categories": categories,
                "without_agreement": values,
            }
        )


@pytest.mark.parametrize(
    "fields", [{"type": "boolean", "min": 0}, {"type": "number", "min": 5, "max": 1}]
)
def test_outcome_range_must_make_sense(fields: dict[str, object]) -> None:
    with pytest.raises(ValidationError, match="min"):
        OutcomeSpec.model_validate({"name": "pct", "description": "d", **fields})
