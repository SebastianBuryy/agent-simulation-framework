"""The least you would accept, between meeting the goal and no deal."""

from typing import Any

import pytest
from convosim.analysis.report import build_report
from convosim.conversation.prompts import build_participant_messages
from convosim.models import Condition, OutcomeSpec, Run, Scenario, SuccessRule
from convosim.models.scenario import Compromise
from convosim.rules import judge_result
from convosim.scenario_io import ScenarioError, is_resolved, resolve_parameters
from convosim.templates import load_template
from pydantic import ValidationError


def with_least(scenario: Scenario, outcome: str = "partly") -> Scenario:
    partly = OutcomeSpec(name="partly", description="True if half was agreed.", type="boolean")
    rule = SuccessRule(all_of=[Condition(outcome=outcome, op="==", value=True)])
    return Scenario.model_validate(
        scenario.model_dump()
        | {
            "outcomes": [*(o.model_dump() for o in scenario.outcomes), partly.model_dump()],
            "compromise": Compromise(statement="Half of it now", rule=rule).model_dump(),
        }
    )


SALARY = {"target_raise_percent": 12, "least_raise_percent": 6}


@pytest.mark.parametrize(
    ("raise_percent", "agreed", "expected"),
    [
        (12, True, (True, False)),
        (8, True, (False, True)),
        (6, True, (False, True)),
        (3, True, (False, False)),
        (0, False, (False, False)),
    ],
)
def test_a_lower_raise_you_would_accept_is_a_compromise(
    raise_percent: float, agreed: bool, expected: tuple[bool, bool]
) -> None:
    scenario = resolve_parameters(load_template("salary_negotiation"), SALARY)
    values = {"agreement_reached": agreed, "final_raise_percent": raise_percent}
    assert judge_result(scenario, values) == expected


def test_without_a_least_there_is_no_compromise(minimal_scenario: Scenario) -> None:
    assert minimal_scenario.compromise is None
    assert judge_result(minimal_scenario, {})[1] is False


def test_the_rule_can_only_use_outcomes_that_exist(minimal_scenario: Scenario) -> None:
    with pytest.raises(ValidationError, match="compromise: unknown outcome 'missing'"):
        with_least(minimal_scenario, "missing")


def _prompt(scenario: Scenario, index: int) -> str:
    person = scenario.participants()[index]
    messages = build_participant_messages(scenario, person, strategy=None, mood=None, transcript=[])
    return messages[0]["content"]


def test_only_your_side_knows_the_least_you_would_accept(minimal_scenario: Scenario) -> None:
    scenario = with_least(minimal_scenario)
    assert "Half of it now" in _prompt(scenario, 0)
    assert "Half of it now" not in _prompt(scenario, 1)
    assert "least you would accept" not in _prompt(minimal_scenario, 0)


def test_the_least_is_filled_in_from_the_settings() -> None:
    template = load_template("salary_negotiation")
    resolved = resolve_parameters(template, SALARY)
    assert resolved.compromise is not None
    assert "6%" in resolved.compromise.statement
    assert is_resolved(resolved)
    assert template.compromise is not None
    broken = template.compromise.model_copy(update={"statement": "{{nothing}}"})
    with pytest.raises(ScenarioError):
        resolve_parameters(template.model_copy(update={"compromise": broken}), {})


def test_the_report_counts_compromises_apart(minimal_scenario: Scenario) -> None:
    def run(index: int, **result: Any) -> Run:
        name = minimal_scenario.strategies[0].name
        return Run(id=f"a-{index}", strategy=name, seed=index, status="completed", **result)

    runs = [
        run(0, success=True),
        run(1, success=False, compromise=True),
        run(2, success=False, compromise=True),
        run(3, success=False),
    ]
    (strategy,) = build_report(with_least(minimal_scenario), runs).strategies
    assert (strategy.successes, strategy.compromises, strategy.runs_scored) == (1, 2, 4)
    assert strategy.success_rate == 0.25
