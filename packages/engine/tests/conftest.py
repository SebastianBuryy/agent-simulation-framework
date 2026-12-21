import pytest
from convosim.models import (
    Condition,
    OutcomeSpec,
    Parameter,
    ParamRef,
    Persona,
    Scenario,
    Strategy,
    SuccessRule,
)


@pytest.fixture
def minimal_scenario() -> Scenario:
    return Scenario(
        id="minimal",
        title="Minimal raise conversation",
        situation="Alex asks Dana for a {{target}}% raise.",
        parameters=[
            Parameter(
                name="target",
                label="Target raise",
                type="number",
                default=10,
                unit="%",
                min=0,
                max=100,
            )
        ],
        protagonist=Persona(
            name="Alex",
            role="Engineer asking for a raise",
            public_profile="Senior engineer who wants a {{target}}% raise.",
            private_brief="You will accept nothing below {{target}}%.",
            moods=["confident", "nervous"],
        ),
        counterparts=[
            Persona(
                name="Dana",
                role="Engineering manager",
                public_profile="Manager with a tight budget.",
                private_brief="You can approve at most 8%.",
            ),
            Persona(
                name="Priya",
                role="HR partner",
                public_profile="Joins to confirm policy.",
                private_brief="Enforce the salary bands.",
                joins_at_turn=4,
            ),
        ],
        strategies=[
            Strategy(name="direct", instructions="State the {{target}}% ask up front."),
            Strategy(name="soft", instructions="Build rapport before asking."),
        ],
        outcomes=[
            OutcomeSpec(name="agreed", description="A raise was agreed.", type="boolean"),
            OutcomeSpec(
                name="raise_percent", description="Agreed raise in percent.", type="number"
            ),
            OutcomeSpec(
                name="deal_type",
                description="Shape of the deal.",
                type="category",
                categories=["raise", "deferred", "refused"],
            ),
            OutcomeSpec(name="notes", description="Free-form notes.", type="text"),
        ],
        success_rule=SuccessRule(
            all_of=[
                Condition(outcome="agreed", op="==", value=True),
                Condition(outcome="raise_percent", op=">=", value=ParamRef(param="target")),
            ]
        ),
    )
