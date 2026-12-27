"""Shapes the API sends and receives. The web client's types are generated from these."""

import json
from datetime import datetime
from typing import Annotated, Any, Literal

from convosim.analysis.report import Report
from convosim.builder import Answered, Hint
from convosim.builder.account import MAX_DESCRIPTION
from convosim.conversation.prompts import SYSTEM_SPEAKER
from convosim.models import (
    OutcomeValue,
    ParamValue,
    Run,
    RunStatus,
    Scenario,
    TraitLevels,
    Turn,
)
from convosim.simulation import DEFAULT_RUNS_PER_STRATEGY
from pydantic import BaseModel, Field, model_validator

# More than there are questions.
_MOST_ANSWERS = 10

SimulationStatus = Literal["running", "finished", "cancelled", "interrupted", "failed"]


class PersonSummary(BaseModel):
    name: str
    role: str


class TemplateSummary(BaseModel):
    id: str
    title: str
    situation: str
    protagonist: PersonSummary
    counterparts: list[PersonSummary]
    strategies: list[str]


class _Request(BaseModel):
    @model_validator(mode="before")
    @classmethod
    def _check_characters(cls, data: Any) -> Any:
        # Half an emoji is a valid string in Python, but it cannot be sent to a model or back.
        if isinstance(data, dict):
            try:
                json.dumps(data, ensure_ascii=False).encode()
            except UnicodeEncodeError:
                raise ValueError("the text contains a broken character") from None
        return data  # pyright: ignore[reportUnknownVariableType]


class AskAboutScenario(_Request):
    description: str = Field(min_length=1, max_length=MAX_DESCRIPTION)
    provider: str = "ollama"


class DescribeScenario(AskAboutScenario):
    answers: list[Answered] = Field(default=[], max_length=_MOST_ANSWERS)


class SaveScenario(BaseModel):
    """`scenario` is checked by the route, which can then say what is wrong in one sentence."""

    scenario: dict[str, Any]


class ScenarioSummary(BaseModel):
    """One of the user's own scenarios."""

    id: str
    title: str
    protagonist: PersonSummary
    counterparts: list[PersonSummary]
    updated_at: datetime


class SavedScenario(BaseModel):
    id: str
    description: str
    scenario: Scenario
    hints: list[Hint]


class ProviderInfo(BaseModel):
    name: str
    model: str
    kind: Literal["local", "hosted"]
    recommended: bool
    ready: bool
    problem: str | None
    max_runs_per_strategy: int
    is_priced: bool


class Estimate(BaseModel):
    runs: int
    seconds: float
    cost_usd: float | None


class StartSimulation(_Request):
    """Names either a template or one of the user's own scenarios."""

    template_id: str | None = None
    scenario_id: str | None = None
    parameters: dict[str, ParamValue] = {}
    provider: str = "ollama"
    runs_per_strategy: int = Field(default=DEFAULT_RUNS_PER_STRATEGY, ge=1)
    max_cost_usd: float | None = Field(default=None, gt=0)


class RunMore(BaseModel):
    """`runs_per_strategy` is the new total. The cost cap is for the added runs alone."""

    runs_per_strategy: int
    max_cost_usd: float | None = Field(default=None, gt=0)


class TurnMark(BaseModel):
    """Who spoke and for how long, enough to draw a conversation without its text."""

    speaker: str
    length: int


class TurningLine(BaseModel):
    """The line on which a conversation turned, and why the judge picked it."""

    turn_index: int
    speaker: str
    text: str
    reason: str


class RunSummary(BaseModel):
    id: str
    strategy: str
    status: RunStatus
    success: bool | None
    compromise: bool
    ended_naturally: bool | None
    moods: dict[str, str]
    traits: dict[str, TraitLevels]
    outcome_values: dict[str, OutcomeValue]
    error: str | None
    shape: list[TurnMark]
    turning_line: TurningLine | None


class SimulationSummary(BaseModel):
    id: str
    template_id: str
    scenario_id: str | None
    title: str
    provider: str
    model: str
    status: SimulationStatus
    runs_per_strategy: int
    runs_total: int
    runs_finished: int
    runs_scored: int = Field(description="Those with a result. The others failed.")
    successes: int
    compromises: int
    created_at: datetime
    finished_at: datetime | None


class SimulationDetail(SimulationSummary):
    scenario: Scenario
    max_cost_usd: float | None
    error: str | None
    runs: list[RunSummary]
    report: Report


class ActiveRun(BaseModel):
    """A conversation that is still going, with what has been said so far."""

    id: str
    strategy: str
    traits: dict[str, TraitLevels]
    turns: list[Turn]


class SnapshotEvent(BaseModel):
    type: Literal["snapshot"] = "snapshot"
    simulation: SimulationDetail
    active: list[ActiveRun]


class RunStartedEvent(BaseModel):
    type: Literal["run_started"] = "run_started"
    run_id: str
    strategy: str
    traits: dict[str, TraitLevels]


class TurnEvent(BaseModel):
    type: Literal["turn"] = "turn"
    run_id: str
    turn: Turn


class RunFinishedEvent(BaseModel):
    type: Literal["run_finished"] = "run_finished"
    run: RunSummary
    report: Report


class FinishedEvent(BaseModel):
    type: Literal["finished"] = "finished"
    simulation: SimulationDetail


StreamEvent = Annotated[
    SnapshotEvent | RunStartedEvent | TurnEvent | RunFinishedEvent | FinishedEvent,
    Field(discriminator="type"),
]


def summarise_run(run: Run) -> RunSummary:
    return RunSummary(
        **run.model_dump(include=set(RunSummary.model_fields) - {"shape", "turning_line"}),
        shape=[TurnMark(speaker=turn.speaker, length=len(turn.text)) for turn in run.turns],
        turning_line=_turning_line(run),
    )


def _turning_line(run: Run) -> TurningLine | None:
    point = run.analysis.turning_point if run.analysis else None
    if point is None:
        return None
    # A note that someone joined has the same index as the message after it.
    spoken = (turn for turn in run.turns if turn.speaker != SYSTEM_SPEAKER)
    turn = next((turn for turn in spoken if turn.index == point.turn_index), None)
    return turn and TurningLine(
        turn_index=turn.index, speaker=turn.speaker, text=turn.text, reason=point.reason
    )
