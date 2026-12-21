import pytest
from convosim.providers.fake import FakeProvider
from convosim.scenario_io import ScenarioError, resolve_parameters, scenario_to_yaml
from convosim.simulation import run_simulation
from convosim.templates import list_templates, load_template


def test_list_templates() -> None:
    templates = {t.id: t.title for t in list_templates()}
    assert templates["salary_negotiation"] == "Ask for a raise"


def test_load_and_resolve_salary() -> None:
    resolved = resolve_parameters(load_template("salary_negotiation"), {})
    dump = scenario_to_yaml(resolved)
    assert "{{" not in dump
    assert "70000" in dump
    assert "12" in dump


def test_unknown_template_error_lists_ids() -> None:
    with pytest.raises(ScenarioError, match="salary_negotiation"):
        load_template("does_not_exist")


async def test_salary_runs_end_to_end_with_fake() -> None:
    scenario = resolve_parameters(load_template("salary_negotiation"), {})
    result = await run_simulation(scenario, FakeProvider(), runs_per_strategy=2)
    assert len(result.report.strategies) == 4
