from convosim.models import Condition, ParamRef, Scenario, SuccessRule
from convosim.rules import evaluate_rule

PARAMS = {"target": 10.0}


def test_all_of_true(minimal_scenario: Scenario) -> None:
    outcome = {"agreed": True, "raise_percent": 12.0}
    assert evaluate_rule(minimal_scenario.success_rule, outcome, PARAMS)


def test_all_of_false_when_one_fails(minimal_scenario: Scenario) -> None:
    outcome = {"agreed": True, "raise_percent": 8.0}
    assert not evaluate_rule(minimal_scenario.success_rule, outcome, PARAMS)


def test_any_of() -> None:
    rule = SuccessRule(
        any_of=[
            Condition(outcome="agreed", op="==", value=True),
            Condition(outcome="raise_percent", op=">=", value=5),
        ]
    )
    assert evaluate_rule(rule, {"agreed": False, "raise_percent": 6.0}, {})
    assert not evaluate_rule(rule, {"agreed": False, "raise_percent": 4.0}, {})


def test_param_ref_resolved() -> None:
    rule = SuccessRule(
        all_of=[Condition(outcome="raise_percent", op=">=", value=ParamRef(param="target"))]
    )
    assert evaluate_rule(rule, {"raise_percent": 15.0}, {"target": 15.0})
    assert not evaluate_rule(rule, {"raise_percent": 15.0}, {"target": 16.0})


def test_in_operator() -> None:
    rule = SuccessRule(
        all_of=[Condition(outcome="deal_type", op="in", value=["raise", "deferred"])]
    )
    assert evaluate_rule(rule, {"deal_type": "deferred"}, {})
    assert not evaluate_rule(rule, {"deal_type": "refused"}, {})


def test_missing_or_none_outcome_is_false() -> None:
    rule = SuccessRule(all_of=[Condition(outcome="agreed", op="==", value=True)])
    assert not evaluate_rule(rule, {"agreed": None}, {})
    assert not evaluate_rule(rule, {}, {})


def test_not_equal_with_none_is_false() -> None:
    rule = SuccessRule(all_of=[Condition(outcome="agreed", op="!=", value=True)])
    assert not evaluate_rule(rule, {"agreed": None}, {})


def test_bool_equality_not_confused_with_numbers() -> None:
    numeric = SuccessRule(all_of=[Condition(outcome="agreed", op="==", value=1)])
    boolean = SuccessRule(all_of=[Condition(outcome="agreed", op="==", value=True)])
    assert not evaluate_rule(numeric, {"agreed": True}, {})
    assert not evaluate_rule(boolean, {"agreed": 1.0}, {})
    assert evaluate_rule(boolean, {"agreed": True}, {})


def test_bool_is_not_a_number_for_ordering() -> None:
    rule = SuccessRule(all_of=[Condition(outcome="raise_percent", op=">=", value=0)])
    assert not evaluate_rule(rule, {"raise_percent": True}, {})


def test_type_mismatch_is_false_not_error() -> None:
    rule = SuccessRule(all_of=[Condition(outcome="deal_type", op=">", value=3)])
    assert not evaluate_rule(rule, {"deal_type": "raise"}, {})
