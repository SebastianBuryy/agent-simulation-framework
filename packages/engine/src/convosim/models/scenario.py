"""Scenario definition: personas, strategies, outcomes and the success rule."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from convosim.models.traits import TraitName, TraitRange

type ParamValue = float | str

_IDENTIFIER = r"^[a-z][a-z0-9_]*$"
_RESERVED_SPEAKER = "system"
_ORDERING_OPS = frozenset({">=", "<=", ">", "<"})


class _Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, json_schema_serialization_defaults_required=True
    )


class Parameter(_Model):
    """A user-tunable value that scenario text and rules may reference."""

    name: str = Field(pattern=_IDENTIFIER)
    label: str
    type: Literal["number", "text", "choice"]
    default: ParamValue
    unit: str | None = None
    min: float | None = None
    max: float | None = None
    choices: list[str] | None = None

    @model_validator(mode="after")
    def _check_default(self) -> Self:
        if self.type == "choice":
            if not self.choices:
                raise ValueError(f"parameter '{self.name}': choice type requires choices")
            if self.default not in self.choices:
                raise ValueError(f"parameter '{self.name}': default must be one of the choices")
        elif self.type == "number":
            if isinstance(self.default, str):
                raise ValueError(f"parameter '{self.name}': number type requires a numeric default")
            if self.min is not None and self.default < self.min:
                raise ValueError(f"parameter '{self.name}': default is below min {self.min:g}")
            if self.max is not None and self.default > self.max:
                raise ValueError(f"parameter '{self.name}': default is above max {self.max:g}")
        return self


class Persona(_Model):
    name: str
    role: str
    public_profile: str
    private_brief: str
    joins_at_turn: int = Field(default=0, ge=0)
    moods: list[str] = []
    traits: dict[TraitName, TraitRange] = {}
    reason: str = Field(
        default="",
        description="Why they are against it at first, as they would say it. Someone with a reason "
        "agrees only once enough has answered it. Empty for someone who just talks.",
    )
    worry: str = Field(
        default="", description="What is really behind the reason. They say it when asked."
    )
    model: str | None = None


class Strategy(_Model):
    name: str
    instructions: str


class OutcomeSpec(_Model):
    """A fact the judge extracts from each finished conversation.

    `without_agreement` lists the values the outcome may take when the two sides
    did not agree on anything. Any other value then becomes the first one listed.

    `said_by` names the counterparts who must each say so in their own words. Without words
    from every one of them the outcome is false, whatever the judge thinks.

    `percent_above` names a number parameter and makes the outcome a percentage above it.
    The judge then reports the figure people named and code works out the percentage.
    """

    name: str = Field(pattern=_IDENTIFIER)
    description: str
    type: Literal["boolean", "number", "category", "text"]
    categories: list[str] | None = None
    without_agreement: list[bool | float | str] | None = None
    said_by: list[str] | None = None
    percent_above: str | None = None
    min: float | None = None
    max: float | None = None

    @model_validator(mode="after")
    def _check_categories(self) -> Self:
        if self.type == "category" and not self.categories:
            raise ValueError(f"outcome '{self.name}': category type requires categories")
        if self.type != "category" and self.categories is not None:
            raise ValueError(f"outcome '{self.name}': categories are only valid for category type")
        return self

    @model_validator(mode="after")
    def _check_range(self) -> Self:
        if self.type != "number" and (self.min is not None or self.max is not None):
            raise ValueError(f"outcome '{self.name}': min and max are only valid for number type")
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError(f"outcome '{self.name}': min is above max")
        if self.type != "number" and self.percent_above is not None:
            raise ValueError(f"outcome '{self.name}': percent_above is only valid for number type")
        return self

    @model_validator(mode="after")
    def _check_said_by(self) -> Self:
        if self.said_by is not None and self.type != "boolean":
            raise ValueError(f"outcome '{self.name}': said_by is only valid for boolean type")
        return self

    @model_validator(mode="after")
    def _check_without_agreement(self) -> Self:
        if self.without_agreement is None:
            return self
        if not self.without_agreement or not all(map(self._fits, self.without_agreement)):
            raise ValueError(
                f"outcome '{self.name}': without_agreement needs at least one value, "
                f"each a valid {self.type}"
            )
        return self

    def _fits(self, value: bool | float | str) -> bool:
        match self.type:
            case "boolean":
                return isinstance(value, bool)
            case "number":
                return not isinstance(value, bool | str)
            case "category":
                return value in (self.categories or [])
            case "text":
                return isinstance(value, str)


class ParamRef(_Model):
    """A reference to a scenario parameter, resolved when the rule is evaluated."""

    param: str


class Condition(_Model):
    outcome: str
    op: Literal["==", "!=", ">=", "<=", ">", "<", "in"]
    value: bool | float | str | list[str] | ParamRef


class SuccessRule(_Model):
    all_of: list[Condition] = []
    any_of: list[Condition] = []

    @model_validator(mode="after")
    def _check_exactly_one(self) -> Self:
        if bool(self.all_of) == bool(self.any_of):
            raise ValueError("success_rule needs exactly one of all_of or any_of")
        return self

    @property
    def conditions(self) -> list[Condition]:
        return self.all_of or self.any_of


class Limits(_Model):
    max_turns: int = Field(default=12, ge=2, le=40)


class Compromise(_Model):
    """The least the protagonist would accept when the goal is out of reach.

    `statement` is what the protagonist is told, and `rule` is how a conversation is scored.
    """

    statement: str = Field(min_length=1)
    rule: SuccessRule


class Scenario(_Model):
    schema_version: Literal[1] = 1
    id: str
    title: str
    situation: str
    parameters: list[Parameter] = []
    parameter_values: dict[str, ParamValue] = {}
    protagonist: Persona
    counterparts: list[Persona] = Field(min_length=1, max_length=5)
    strategies: list[Strategy] = Field(min_length=1, max_length=4)
    outcomes: list[OutcomeSpec] = Field(min_length=1)
    success_rule: SuccessRule
    compromise: Compromise | None = None
    limits: Limits = Limits()
    guesses: list[str] = Field(
        default=[],
        description="Texts of this scenario that a draft made up. One that was edited since "
        "matches nothing any more, and so is no longer a guess.",
    )

    def participants(self) -> list[Persona]:
        """All personas, protagonist first."""
        return [self.protagonist, *self.counterparts]

    @model_validator(mode="after")
    def _check_personas(self) -> Self:
        names = [p.name.casefold() for p in self.participants()]
        if len(set(names)) != len(names):
            raise ValueError("persona names must be unique (case-insensitive)")
        if _RESERVED_SPEAKER in names:
            raise ValueError(f"persona name '{_RESERVED_SPEAKER}' is reserved")
        if self.protagonist.joins_at_turn != 0:
            raise ValueError("the protagonist must join at turn 0")
        if all(c.joins_at_turn > 0 for c in self.counterparts):
            raise ValueError("at least one counterpart must join at turn 0")
        return self

    @model_validator(mode="after")
    def _check_unique_names(self) -> Self:
        for kind, names in (
            ("strategy", [s.name for s in self.strategies]),
            ("outcome", [o.name for o in self.outcomes]),
            ("parameter", [p.name for p in self.parameters]),
        ):
            if len(set(names)) != len(names):
                raise ValueError(f"{kind} names must be unique")
        return self

    @model_validator(mode="after")
    def _check_percent_bases(self) -> Self:
        positive = {p.name for p in self.parameters if p.type == "number" and (p.min or 0) > 0}
        for outcome in self.outcomes:
            base = outcome.percent_above
            if base is not None and base not in positive:
                raise ValueError(
                    f"outcome '{outcome.name}': percent_above needs a number parameter "
                    f"with a min above 0, but got '{base}'"
                )
        return self

    @model_validator(mode="after")
    def _check_rules(self) -> Self:
        self._check_rule("success_rule", self.success_rule)
        if self.compromise:
            self._check_rule("compromise", self.compromise.rule)
        return self

    def _check_rule(self, field: str, rule: SuccessRule) -> None:
        outcomes = {o.name: o for o in self.outcomes}
        params = {p.name for p in self.parameters}
        for cond in rule.conditions:
            outcome = outcomes.get(cond.outcome)
            if outcome is None:
                raise ValueError(f"{field}: unknown outcome '{cond.outcome}'")
            if outcome.type == "text":
                raise ValueError(f"{field}: text outcome '{cond.outcome}' cannot be tested")
            if cond.op == "in" and not isinstance(cond.value, list):
                raise ValueError(f"{field}: 'in' requires a list value")
            if cond.op in _ORDERING_OPS and outcome.type != "number":
                raise ValueError(
                    f"{field}: '{cond.op}' requires a number outcome, "
                    f"but '{cond.outcome}' is {outcome.type}"
                )
            if isinstance(cond.value, ParamRef) and cond.value.param not in params:
                raise ValueError(f"{field}: unknown parameter '{cond.value.param}'")
