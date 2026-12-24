"""Runs every strategy of a scenario many times and reports the odds."""

import asyncio
import logging
import re
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel

from convosim.analysis.judge import JudgeFailed, judge_run
from convosim.analysis.report import Report, build_report
from convosim.analysis.themes import ObjectionTheme, group_objections
from convosim.analysis.themes import max_calls as max_grouping_calls
from convosim.conversation.character import pick_moods, pick_traits
from convosim.conversation.loop import run_conversation
from convosim.conversation.prompts import SYSTEM_SPEAKER
from convosim.models import Run, Scenario, Strategy, TraitLevels, Turn, Usage
from convosim.providers.base import ChatMessage, Completion, Provider, ProviderError
from convosim.rules import evaluate_rule
from convosim.scenario_io import is_resolved

RUN_CAPS: dict[str, int] = {"local": 25, "hosted": 100}
DEFAULT_RUNS_PER_STRATEGY = 10

_JUDGE_CALLS_PER_RUN = 3
_logger = logging.getLogger(__name__)
_NON_SLUG = re.compile(r"[^a-z0-9]+")


class BudgetExceeded(RuntimeError):
    """Raised when a simulation has used up its call or cost allowance."""


class Budget:
    """Shared call and cost allowance for one simulation.

    Methods are synchronous, so each check-and-increment is atomic under asyncio.
    """

    def __init__(self, *, max_calls: int, max_cost_usd: float | None = None) -> None:
        self._max_calls = max_calls
        self._max_cost_usd = max_cost_usd
        self._calls = 0
        self._cost_usd = 0.0

    @property
    def calls(self) -> int:
        return self._calls

    @property
    def cost_usd(self) -> float:
        return self._cost_usd

    def charge_call(self) -> None:
        """Reserves one provider call, or raises `BudgetExceeded` if none is left."""
        if self._calls >= self._max_calls:
            raise BudgetExceeded(f"call budget of {self._max_calls} exhausted")
        if self._max_cost_usd is not None and self._cost_usd >= self._max_cost_usd:
            raise BudgetExceeded(f"cost budget of ${self._max_cost_usd:.2f} exhausted")
        self._calls += 1

    def add_cost(self, usd: float) -> None:
        self._cost_usd += usd


def default_budget(
    scenario: Scenario, total_runs: int, *, max_cost_usd: float | None = None
) -> Budget:
    """A call allowance for every run's longest conversation, its judge and the final grouping."""
    calls_per_run = scenario.limits.max_turns + _JUDGE_CALLS_PER_RUN
    return Budget(
        max_calls=total_runs * calls_per_run + max_grouping_calls(total_runs),
        max_cost_usd=max_cost_usd,
    )


class RunStarted(BaseModel):
    type: Literal["run_started"] = "run_started"
    run_id: str
    strategy: str
    traits: dict[str, TraitLevels] = {}


class TurnEvent(BaseModel):
    type: Literal["turn"] = "turn"
    run_id: str
    turn: Turn


class RunFinished(BaseModel):
    type: Literal["run_finished"] = "run_finished"
    run: Run


class SimulationFinished(BaseModel):
    type: Literal["simulation_finished"] = "simulation_finished"
    report: Report


SimulationEvent = RunStarted | TurnEvent | RunFinished | SimulationFinished
EventHandler = Callable[[SimulationEvent], Awaitable[None]]


@dataclass
class SimulationResult:
    runs: list[Run]
    report: Report


@dataclass(frozen=True)
class _RunPlan:
    id: str
    strategy: Strategy
    seed: int
    position: int


async def run_simulation(
    scenario: Scenario,
    provider: Provider,
    *,
    runs_per_strategy: int = DEFAULT_RUNS_PER_STRATEGY,
    judge_model: str | None = None,
    base_seed: int = 0,
    budget: Budget | None = None,
    on_event: EventHandler | None = None,
) -> SimulationResult:
    """Simulates `runs_per_strategy` conversations for each strategy, concurrently.

    A run that fails, runs out of budget or cannot be judged is recorded with the
    matching status and never stops the others. Events are awaited in order within
    a run, and an exception raised by `on_event` is logged and otherwise ignored.
    Raises `ValueError` when the scenario has not been resolved with
    `resolve_parameters` or `runs_per_strategy` is outside the provider's cap.
    """
    if not is_resolved(scenario):
        raise ValueError("scenario must be resolved with resolve_parameters before simulating")
    _validate_run_count(provider, runs_per_strategy)
    plans = _plan_runs(scenario, runs_per_strategy, base_seed)
    simulation = _Simulation(
        scenario,
        provider,
        judge_model,
        budget or default_budget(scenario, len(plans)),
        on_event,
    )
    async with asyncio.TaskGroup() as group:
        # Taking one run per strategy at a time lets every strategy's odds fill in evenly.
        tasks = {
            plan.id: group.create_task(simulation.execute(plan))
            for plan in sorted(plans, key=lambda plan: plan.position)
        }
    runs = [tasks[plan.id].result() for plan in plans]
    report = build_report(scenario, runs, await simulation.group(runs))
    await simulation.emit(SimulationFinished(report=report))
    return SimulationResult(runs=runs, report=report)


def _validate_run_count(provider: Provider, runs_per_strategy: int) -> None:
    config = provider.config
    cap = RUN_CAPS[config.kind]
    if not 1 <= runs_per_strategy <= cap:
        raise ValueError(
            f"runs_per_strategy must be between 1 and {cap} "
            f"for {config.kind} provider '{config.name}'"
        )


def _plan_runs(scenario: Scenario, runs_per_strategy: int, base_seed: int) -> list[_RunPlan]:
    plans: list[_RunPlan] = []
    slugs: set[str] = set()
    for position, strategy in enumerate(scenario.strategies):
        slug = _NON_SLUG.sub("-", strategy.name.lower()).strip("-")
        if not slug or slug in slugs:
            slug = f"s{position}"
        slugs.add(slug)
        for index in range(runs_per_strategy):
            plans.append(_RunPlan(f"{slug}-{index:03d}", strategy, base_seed + len(plans), index))
    return plans


class _MeteredProvider:
    """Charges the budget for every completion and totals the usage of one run."""

    def __init__(self, provider: Provider, budget: Budget) -> None:
        self.config = provider.config
        self.usage = Usage()
        self._provider = provider
        self._budget = budget

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        temperature: float = 0.8,
        json_schema: dict[str, Any] | None = None,
    ) -> Completion:
        self._budget.charge_call()
        completion = await self._provider.complete(
            messages, model=model, temperature=temperature, json_schema=json_schema
        )
        cost = self.config.cost(completion.input_tokens, completion.output_tokens)
        self._budget.add_cost(cost)
        self.usage += Usage(
            calls=1,
            input_tokens=completion.input_tokens,
            output_tokens=completion.output_tokens,
            cost_usd=cost,
        )
        return completion

    async def aclose(self) -> None:
        await self._provider.aclose()


class _Simulation:
    def __init__(
        self,
        scenario: Scenario,
        provider: Provider,
        judge_model: str | None,
        budget: Budget,
        on_event: EventHandler | None,
    ) -> None:
        self._scenario = scenario
        self._provider = provider
        self._judge_model = judge_model
        self._budget = budget
        self._on_event = on_event
        # Starting every conversation at once would only make them all finish at the end.
        self._slots = asyncio.Semaphore(provider.config.concurrency)

    async def emit(self, event: SimulationEvent) -> None:
        """Delivers `event` to the handler. A failing handler is logged, never propagated."""
        if self._on_event is None:
            return
        try:
            await self._on_event(event)
        except Exception:
            _logger.exception("on_event handler failed for %s event", event.type)

    async def group(self, runs: Sequence[Run]) -> list[ObjectionTheme]:
        """Groups objections. The report is still useful without them, so failures are logged."""
        provider = _MeteredProvider(self._provider, self._budget)
        try:
            return await group_objections(runs, provider, model=self._judge_model)
        except (BudgetExceeded, ProviderError) as exc:
            _logger.warning("could not group objections: %s", exc)
            return []

    async def execute(self, plan: _RunPlan) -> Run:
        """Waits for a free slot, then plays one run to a terminal status, emitting its events."""
        async with self._slots:
            return await self._execute(plan)

    async def _execute(self, plan: _RunPlan) -> Run:
        started = time.perf_counter()
        run = Run(
            id=plan.id,
            strategy=plan.strategy.name,
            seed=plan.seed,
            status="failed",
            moods=pick_moods(self._scenario, plan.seed),
            traits=pick_traits(self._scenario, plan.seed),
        )
        await self.emit(RunStarted(run_id=plan.id, strategy=plan.strategy.name, traits=run.traits))
        provider = _MeteredProvider(self._provider, self._budget)
        try:
            await self._play(plan, run, provider)
        except BudgetExceeded as exc:
            _finish(run, "aborted", str(exc))
        except JudgeFailed as exc:
            _finish(run, "extraction_failed", str(exc))
        except ProviderError as exc:
            _finish(run, "failed", str(exc))
        except Exception as exc:
            _logger.exception("run %s failed unexpectedly", plan.id)
            _finish(run, "failed", str(exc) or type(exc).__name__)
        run.usage = provider.usage
        run.duration_s = time.perf_counter() - started
        await self.emit(RunFinished(run=run))
        return run

    async def _play(self, plan: _RunPlan, run: Run, provider: Provider) -> None:
        async def on_turn(turn: Turn) -> None:
            run.turns.append(turn)
            await self.emit(TurnEvent(run_id=plan.id, turn=turn))

        conversation = await run_conversation(
            self._scenario,
            plan.strategy,
            provider,
            seed=plan.seed,
            on_turn=on_turn,
        )
        run.turns = conversation.turns
        run.ended_naturally = conversation.ended_naturally
        if all(turn.speaker == SYSTEM_SPEAKER for turn in conversation.turns):
            _finish(run, "failed", "empty conversation")
            return
        judged = await judge_run(
            self._scenario, conversation.turns, provider, model=self._judge_model
        )
        run.outcome_values = judged.outcome_values
        run.analysis = judged.analysis
        run.success = evaluate_rule(
            self._scenario.success_rule, judged.outcome_values, self._scenario.parameter_values
        )
        run.status = "completed"


def _finish(
    run: Run, status: Literal["failed", "extraction_failed", "aborted"], error: str
) -> None:
    run.status = status
    run.error = error
