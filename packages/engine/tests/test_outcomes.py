import pytest
from convosim.models import Scenario
from convosim.models.run import Run, Usage
from convosim.outcomes import OutcomeValidationError, validate_outcome_values


def test_coerces_loose_values(minimal_scenario: Scenario) -> None:
    raw = {"agreed": "yes", "raise_percent": "12%", "deal_type": "Raise", "notes": "ok"}
    assert validate_outcome_values(minimal_scenario.outcomes, raw) == {
        "agreed": True,
        "raise_percent": 12.0,
        "deal_type": "raise",
        "notes": "ok",
    }


@pytest.mark.parametrize(
    ("raw_agreed", "expected"),
    [("true", True), ("No", False), (False, False), (True, True), (" YES ", True)],
)
def test_coerces_booleans(minimal_scenario: Scenario, raw_agreed: object, expected: bool) -> None:
    raw = {"agreed": raw_agreed, "raise_percent": 1, "deal_type": "raise", "notes": ""}
    assert validate_outcome_values(minimal_scenario.outcomes, raw)["agreed"] is expected


@pytest.mark.parametrize(
    ("raw_value", "expected"),
    [("82,000", 82000.0), ("£1,500.50", 1500.5), (7, 7.0), (" 3.5 ", 3.5), ("$10", 10.0)],
)
def test_coerces_numbers(minimal_scenario: Scenario, raw_value: object, expected: float) -> None:
    raw = {"agreed": True, "raise_percent": raw_value, "deal_type": "raise", "notes": ""}
    assert validate_outcome_values(minimal_scenario.outcomes, raw)["raise_percent"] == expected


def test_null_allowed(minimal_scenario: Scenario) -> None:
    raw = dict.fromkeys(("agreed", "raise_percent", "deal_type", "notes"))
    assert validate_outcome_values(minimal_scenario.outcomes, raw) == raw


def test_reports_all_problems(minimal_scenario: Scenario) -> None:
    raw = {"agreed": "maybe", "raise_percent": "lots", "deal_type": "promotion"}
    with pytest.raises(OutcomeValidationError) as error:
        validate_outcome_values(minimal_scenario.outcomes, raw)
    message = str(error.value)
    for fragment in ("agreed", "raise_percent", "deal_type", "raise, deferred, refused", "notes"):
        assert fragment in message
    assert "missing" in message


def test_unknown_keys_ignored(minimal_scenario: Scenario) -> None:
    raw = {"agreed": True, "raise_percent": 1, "deal_type": "raise", "notes": "", "foo": "bar"}
    assert "foo" not in validate_outcome_values(minimal_scenario.outcomes, raw)


def test_booleans_are_not_numbers(minimal_scenario: Scenario) -> None:
    raw = {"agreed": True, "raise_percent": True, "deal_type": "raise", "notes": ""}
    with pytest.raises(OutcomeValidationError, match="raise_percent"):
        validate_outcome_values(minimal_scenario.outcomes, raw)


def test_usage_addition() -> None:
    total = Usage(calls=1, input_tokens=10, output_tokens=5, cost_usd=0.5) + Usage(
        calls=2, input_tokens=1
    )
    assert total == Usage(calls=3, input_tokens=11, output_tokens=5, cost_usd=0.5)


def test_run_defaults() -> None:
    run = Run(id="r1", strategy="direct", seed=1, status="completed")
    assert run.turns == []
    assert run.success is None
    assert run.usage == Usage()
