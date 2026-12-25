"""Records produced by a single simulated conversation."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict

from convosim.models.traits import TraitLevels

OutcomeValue = bool | float | str | None
RunStatus = Literal["completed", "extraction_failed", "failed", "aborted"]


class Turn(BaseModel):
    """One utterance. System notes share the index of the next spoken turn."""

    index: int
    speaker: str
    text: str


class Usage(BaseModel):
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0

    def __add__(self, other: Self) -> Self:
        return type(self)(
            calls=self.calls + other.calls,
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cost_usd=self.cost_usd + other.cost_usd,
        )


class TurningPoint(BaseModel):
    turn_index: int
    reason: str


class Agreement(BaseModel):
    """Where the two sides agreed. The terms are only recorded when a figure was at stake."""

    terms: str | None = None
    proposal_turn: int | None = None
    acceptance_turn: int
    acceptance_quote: str


class RunAnalysis(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    turning_point: TurningPoint | None
    objections: list[str]
    agreement: Agreement | None = None


class Run(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: str
    strategy: str
    seed: int
    status: RunStatus
    moods: dict[str, str] = {}
    traits: dict[str, TraitLevels] = {}
    turns: list[Turn] = []
    ended_naturally: bool | None = None
    outcome_values: dict[str, OutcomeValue] = {}
    success: bool | None = None
    # The goal was missed, but the result is one the protagonist would accept.
    compromise: bool = False
    analysis: RunAnalysis | None = None
    usage: Usage = Usage()
    error: str | None = None
    duration_s: float = 0.0
