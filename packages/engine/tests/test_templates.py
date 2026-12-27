import pytest
from convosim.models import OutcomeValue
from convosim.providers.fake import FakeProvider
from convosim.rules import evaluate_rule
from convosim.scenario_io import ScenarioError, resolve_parameters, scenario_to_yaml
from convosim.simulation import run_simulation
from convosim.templates import list_templates, load_template


def test_list_templates() -> None:
    templates = {t.id: t.title for t in list_templates()}
    assert templates["salary_negotiation"] == "Ask for a raise"


TEMPLATE_IDS = [
    "friend_loan",
    "investor_pitch",
    "layoff_notice",
    "parent_driving",
    "rent_increase",
    "salary_negotiation",
]


def test_every_template_is_listed() -> None:
    assert sorted(t.id for t in list_templates()) == TEMPLATE_IDS


@pytest.mark.parametrize("template_id", TEMPLATE_IDS)
def test_every_parameter_is_used(template_id: str) -> None:
    template = load_template(template_id)
    text = scenario_to_yaml(template)
    for parameter in template.parameters:
        in_text = f"{{{{{parameter.name}}}}}" in text
        in_rule = f"param: {parameter.name}" in text
        assert in_text or in_rule, parameter.name


@pytest.mark.parametrize("template_id", TEMPLATE_IDS)
def test_everyone_varies_between_conversations(template_id: str) -> None:
    for person in load_template(template_id).participants():
        assert any(trait.varies for trait in person.traits.values()), person.name


@pytest.mark.parametrize("template_id", TEMPLATE_IDS)
async def test_every_template_runs_with_fake(template_id: str) -> None:
    scenario = resolve_parameters(load_template(template_id), {})
    result = await run_simulation(scenario, FakeProvider(), runs_per_strategy=1)
    assert [run.status for run in result.runs] == ["completed"] * len(scenario.strategies)
    speakers = {turn.speaker for run in result.runs for turn in run.turns}
    assert {p.name for p in scenario.participants()} <= speakers


def test_load_and_resolve_salary() -> None:
    resolved = resolve_parameters(load_template("salary_negotiation"), {})
    dump = scenario_to_yaml(resolved)
    assert "{{" not in dump
    assert "70000" in dump
    brief = resolved.protagonist.private_brief
    assert "at least 12%" in brief
    assert "between 68,000 and 80,000" in brief


def test_salary_deals_need_a_cited_agreement() -> None:
    outcomes = {o.name: o.without_agreement for o in load_template("salary_negotiation").outcomes}
    assert outcomes["agreement_reached"] == [False]
    assert outcomes["final_raise_percent"] == [0]
    assert outcomes["deal_type"] == ["deferred", "refused"]


def test_judge_can_convert_salaries_to_percentages() -> None:
    resolved = resolve_parameters(load_template("salary_negotiation"), {})
    raise_percent = next(o for o in resolved.outcomes if o.name == "final_raise_percent")
    assert "70000" in raise_percent.description


def test_unknown_template_error_lists_ids() -> None:
    with pytest.raises(ScenarioError, match="salary_negotiation"):
        load_template("does_not_exist")


async def test_salary_runs_end_to_end_with_fake() -> None:
    scenario = resolve_parameters(load_template("salary_negotiation"), {})
    result = await run_simulation(scenario, FakeProvider(), runs_per_strategy=2)
    assert len(result.report.strategies) == 4
    speakers = {turn.speaker for run in result.runs for turn in run.turns}
    assert {"Alex", "Dana", "Priya"} <= speakers


def test_dana_knows_the_current_salary() -> None:
    resolved = resolve_parameters(load_template("salary_negotiation"), {"current_salary": 61000})
    dana = resolved.counterparts[0]
    assert dana.name == "Dana"
    assert "61000" in dana.private_brief


def test_every_strategy_can_reach_the_target_raise() -> None:
    resolved = resolve_parameters(load_template("salary_negotiation"), {"target_raise_percent": 11})
    promotion = next(s for s in resolved.strategies if s.name == "Promotion path")
    assert "11%" in promotion.instructions


def test_salary_raise_is_bounded_as_a_percentage() -> None:
    outcomes = {o.name: o for o in load_template("salary_negotiation").outcomes}
    raise_percent = outcomes["final_raise_percent"]
    assert (raise_percent.min, raise_percent.max) == (0, 100)


def test_only_rachel_knows_why_it_is_jordans_role() -> None:
    reason = "The night shift is closing."
    resolved = resolve_parameters(load_template("layoff_notice"), {"role_reason": reason})
    why_answered = next(o for o in resolved.outcomes if o.name == "why_answered")
    assert reason in resolved.protagonist.private_brief
    assert reason in why_answered.description
    for person in resolved.counterparts:
        assert reason not in f"{person.private_brief} {person.reason} {person.worry}"


@pytest.mark.parametrize(
    ("changed", "met"),
    [
        ({}, True),
        ({"jordan_state": "steady"}, True),
        ({"why_answered": False}, False),
        ({"moved_to_next_steps": False}, False),
        ({"news_understood": False}, False),
        ({"false_hope_given": True}, False),
        ({"jordan_state": "hostile"}, False),
    ],
)
def test_layoff_goal_needs_an_answer_and_a_next_step(
    changed: dict[str, OutcomeValue], met: bool
) -> None:
    rule = resolve_parameters(load_template("layoff_notice"), {}).success_rule
    values: dict[str, OutcomeValue] = {
        "news_understood": True,
        "why_answered": True,
        "moved_to_next_steps": True,
        "false_hope_given": False,
        "jordan_state": "upset",
    }
    assert evaluate_rule(rule, values | changed, {}) is met


DECIDERS = {
    "friend_loan": {"Leo"},
    "investor_pitch": {"Marcus"},
    "layoff_notice": {"Jordan"},
    "parent_driving": {"Robert"},
    "rent_increase": {"Graham"},
    "salary_negotiation": {"Dana"},
}


@pytest.mark.parametrize("template_id", TEMPLATE_IDS)
def test_whoever_decides_has_a_reason_and_a_worry(template_id: str) -> None:
    people = load_template(template_id).counterparts
    assert {p.name for p in people if p.reason} == DECIDERS[template_id]
    assert {p.name for p in people if p.worry} == DECIDERS[template_id]


@pytest.mark.parametrize(
    ("template_id", "request_for"),
    [
        ("parent_driving", "ask him directly to stop driving."),
        ("friend_loan", "ask him for a date."),
        ("rent_increase", "ask him for a rent of 1000 GBP."),
    ],
)
def test_every_approach_asks_for_the_same_thing(template_id: str, request_for: str) -> None:
    """Otherwise the report compares what was asked for and not how."""
    scenario = resolve_parameters(load_template(template_id), {})
    for strategy in scenario.strategies:
        assert strategy.instructions.endswith(request_for), strategy.name


def test_a_driving_assessment_is_a_compromise() -> None:
    scenario = resolve_parameters(load_template("parent_driving"), {})
    values: dict[str, OutcomeValue] = {
        "commitment_made": True,
        "result": "assessment",
        "closeness": "closer",
    }
    assert scenario.compromise
    assert not evaluate_rule(scenario.success_rule, values, {})
    assert evaluate_rule(scenario.compromise.rule, values, {})
    assert evaluate_rule(scenario.success_rule, {**values, "result": "stops_driving"}, {})
