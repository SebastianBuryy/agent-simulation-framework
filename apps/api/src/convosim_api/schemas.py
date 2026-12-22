"""Shapes the API sends and receives. The web client's types are generated from these."""

from datetime import datetime
from typing import Annotated, Literal

from convosim.analysis.report import Report
from convosim.models import OutcomeValue, ParamValue, Run, RunStatus, Scenario, Turn
from convosim.simulation import DEFAULT_RUNS_PER_STRATEGY
from pydantic import BaseModel, Field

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


class ProviderInfo(BaseModel):
    name: str
    model: str
    kind: Literal["local", "hosted"]
    ready: bool
    problem: str | None
    max_runs_per_strategy: int
    is_priced: bool


class Estimate(BaseModel):
    runs: int
    seconds: float
    cost_usd: float | None


class StartSimulation(BaseModel):
    template_id: str
    parameters: dict[str, ParamValue] = {}
    provider: str = "ollama"
    runs_per_strategy: int = Field(default=DEFAULT_RUNS_PER_STRATEGY, ge=1)
    max_cost_usd: float | None = Field(default=None, gt=0)


class TurnMark(BaseModel):
    """Who spoke and for how long, enough to draw a conversation without its text."""

    speaker: str
    length: int


class RunSummary(BaseModel):
    id: str
    strategy: str
    status: RunStatus
    success: bool | None
    ended_naturally: bool | None
    outcome_values: dict[str, OutcomeValue]
    error: str | None
    shape: list[TurnMark]


class SimulationSummary(BaseModel):
    id: str
    template_id: str
    title: str
    provider: str
    model: str
    status: SimulationStatus
    runs_per_strategy: int
    runs_total: int
    runs_finished: int
    successes: int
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
    turns: list[Turn]


class SnapshotEvent(BaseModel):
    type: Literal["snapshot"] = "snapshot"
    simulation: SimulationDetail
    active: list[ActiveRun]


class RunStartedEvent(BaseModel):
    type: Literal["run_started"] = "run_started"
    run_id: str
    strategy: str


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
        **run.model_dump(include=set(RunSummary.model_fields) - {"shape"}),
        shape=[TurnMark(speaker=turn.speaker, length=len(turn.text)) for turn in run.turns],
    )
