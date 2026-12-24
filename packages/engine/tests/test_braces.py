"""Braces that a user typed are their own text. Only a template has placeholders."""

import pytest
from convosim.builder import draft_scenario
from convosim.models import Parameter, Scenario
from convosim.providers.fake import FakeProvider
from convosim.scenario_io import (
    ScenarioError,
    is_resolved,
    resolve_parameters,
    scenario_from_yaml,
    scenario_to_yaml,
)
from convosim.simulation import run_simulation

_TEXTS = ["{{name}}", "{{ first_name }}", "{name}", "{", "}}", "{{}}"]


@pytest.mark.parametrize("typed", _TEXTS)
async def test_a_draft_with_braces_can_be_saved_and_run(typed: str) -> None:
    drafted = (await draft_scenario("Tom owes me money", FakeProvider())).scenario
    line = f"Alex sent Tom a reminder that began with {typed}."
    alex = drafted.protagonist.model_copy(update={"private_brief": line})
    scenario = drafted.model_copy(update={"situation": line, "protagonist": alex})

    resolved = resolve_parameters(scenario_from_yaml(scenario_to_yaml(scenario)), {})
    assert resolved == scenario
    result = await run_simulation(resolved, FakeProvider(), runs_per_strategy=1)
    assert {run.status for run in result.runs} == {"completed"}


async def test_braces_in_a_detail_of_a_template_are_kept(minimal_scenario: Scenario) -> None:
    detail = Parameter(name="reason", label="Reason", type="text", default="none")
    scenario = minimal_scenario.model_copy(
        update={
            "parameters": [*minimal_scenario.parameters, detail],
            "situation": "Alex wants {{target}}% because of this: {{reason}}",
        }
    )
    resolved = resolve_parameters(scenario, {"reason": "The letter said {{first_name}}"})
    assert resolved.situation == "Alex wants 10% because of this: The letter said {{first_name}}"
    result = await run_simulation(resolved, FakeProvider(), runs_per_strategy=1)
    assert {run.status for run in result.runs} == {"completed"}


def test_a_template_still_reports_placeholders_it_cannot_fill(minimal_scenario: Scenario) -> None:
    broken = minimal_scenario.model_copy(update={"situation": "Ask for {{traget}}%."})
    with pytest.raises(ScenarioError, match="traget"):
        resolve_parameters(broken, {})
    resolved = resolve_parameters(minimal_scenario, {})
    assert not is_resolved(resolved.model_copy(update={"situation": "Ask for {{target}}%."}))
