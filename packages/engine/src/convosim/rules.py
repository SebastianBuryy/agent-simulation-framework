"""Evaluation of a scenario's success rule against extracted outcome values."""

import operator
from collections.abc import Callable, Mapping

from convosim.models import Condition, OutcomeValue, ParamRef, Scenario, SuccessRule

_ORDERING: dict[str, Callable[[float, float], bool]] = {
    ">=": operator.ge,
    "<=": operator.le,
    ">": operator.gt,
    "<": operator.lt,
}


def judge_result(
    scenario: Scenario, outcome_values: Mapping[str, OutcomeValue]
) -> tuple[bool, bool]:
    """Returns whether the goal was met and, if not, whether it is an acceptable compromise."""
    given = scenario.parameter_values
    if evaluate_rule(scenario.success_rule, outcome_values, given):
        return True, False
    least = scenario.compromise
    return False, least is not None and evaluate_rule(least.rule, outcome_values, given)


def evaluate_rule(
    rule: SuccessRule,
    outcome_values: Mapping[str, OutcomeValue],
    parameter_values: Mapping[str, float | str],
) -> bool:
    """Returns whether the outcomes satisfy the rule.

    A condition on a missing or null outcome is false, as is any comparison
    between incompatible types. A `ParamRef` that has no value in
    `parameter_values` raises `KeyError`, which scenario validation prevents.
    """
    results = (_holds(c, outcome_values.get(c.outcome), parameter_values) for c in rule.conditions)
    return all(results) if rule.all_of else any(results)


def _holds(
    condition: Condition,
    actual: OutcomeValue,
    parameter_values: Mapping[str, float | str],
) -> bool:
    if actual is None:
        return False
    expected = condition.value
    if isinstance(expected, ParamRef):
        expected = parameter_values[expected.param]
    if isinstance(expected, list):
        return condition.op == "in" and isinstance(actual, str) and actual in expected
    if condition.op == "in":
        return False
    # bool is a subclass of int, so it must be separated before any numeric test.
    if isinstance(actual, bool) or isinstance(expected, bool):
        return _compare_equality(condition.op, actual, expected, both=bool)
    if isinstance(actual, str) or isinstance(expected, str):
        return _compare_equality(condition.op, actual, expected, both=str)
    if condition.op == "==":
        return actual == expected
    if condition.op == "!=":
        return actual != expected
    return _ORDERING[condition.op](actual, expected)


def _compare_equality(op: str, actual: object, expected: object, *, both: type) -> bool:
    """Equality for non-numeric types, false unless both sides have the same type."""
    if not (isinstance(actual, both) and isinstance(expected, both)):
        return False
    if op == "==":
        return actual == expected
    if op == "!=":
        return actual != expected
    return False
