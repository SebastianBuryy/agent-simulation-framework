"""Runs every strategy of a scenario many times and reports the odds."""

import asyncio
import logging
import re
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from convosim.analysis.advice import Advice, find_advice
from convosim.analysis.advice import max_calls as max_advice_calls
from convosim.analysis.judge import JudgeFailed, judge_run
from convosim.analysis.report import Report, build_report
from convosim.analysis.themes import ObjectionTheme, group_objections
from convosim.analysis.themes import max_calls as max_grouping_calls
from convosim.conversation.character import pick_moods, pick_traits
from convosim.conversation.loop import run_conversation
from convosim.conversation.prompts import SYSTEM_SPEAKER
from convosim.models import Run, Scenario, Strategy, TraitLevels, Turn
from convosim.providers.base import Provider, ProviderError
from convosim.rules import judge_result
from convosim.scenario_io import is_resolved
from convosim.stopping import (
    MAX_RUNS_PER_STRATEGY,
    Budget,
    BudgetExceeded,
    FailureWatch,
    GaveUp,
    MeteredProvider,
)

DEFAULT_RUNS_PER_STRATEGY = 10

_JUDGE_CALLS_PER_RUN = 3
_logger = logging.getLogger(__name__)
_NON_SLUG = re.compile(r"[^a-z0-9]+")


def default_budget(
    scenario: Scenario,
    new_runs: int,
    *,
    earlier_runs: int = 0,
    max_cost_usd: float | None = None,
) -> Budget:
    """A call allowance for every new run's longest conversation, its judge and the final analysis.

    Earlier runs are not played again, but their objections are grouped with the new ones.
    """
    # Someone with a reason against it takes two calls per message, one to read and one to answer.
    is_anyone_against = any(person.reason.strip() for person in scenario.counterparts)
    calls_per_turn = 2 if is_anyone_against else 1
    calls_per_run = scenario.limits.max_turns * calls_per_turn + _JUDGE_CALLS_PER_RUN
    return Budget(
        max_calls=new_runs * calls_per_run
        + max_grouping_calls(new_runs + earlier_runs)
        + max_advice_calls(),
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
    stopped_because: str | None = None
    """Why runs were left out, when the model stopped working. None in the normal case."""
    advice: Advice | None = None
    """The part of the report's plan that cannot be worked out again without a model."""


def keep_played(runs: Sequence[Run]) -> list[Run]:
    """Leaves out the runs that broke off for a technical reason, so that they can be repeated."""
    return [run for run in runs if run.status not in ("failed", "aborted")]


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
    earlier: Sequence[Run] = (),
    judge_model: str | None = None,
    base_seed: int = 0,
    budget: Budget | None = None,
    on_event: EventHandler | None = None,
) -> SimulationResult:
    """Simulates `runs_per_strategy` conversations for each strategy, concurrently.

    `earlier` holds runs of the same scenario that are already done. They count towards
    `runs_per_strategy` and the report, and only the missing ones are played.
    A run that fails, runs out of budget or cannot be judged is recorded with the
    matching status and does not stop the others. When the model stops working, the
    remaining runs are aborted and `stopped_because` says why.
    Events are awaited in order within a run, and an exception raised by `on_event` is
    logged and otherwise ignored.
    Raises `ValueError` when the scenario has not been resolved with
    `resolve_parameters` or `runs_per_strategy` is outside the cap.
    """
    if not is_resolved(scenario):
        raise ValueError("scenario must be resolved with resolve_parameters before simulating")
    _validate_run_count(runs_per_strategy)
    plans = _plan_runs(scenario, runs_per_strategy, base_seed)
    done = {run.id: run for run in earlier}
    missing = [plan for plan in plans if plan.id not in done]
    simulation = _Simulation(
        scenario,
        provider,
        judge_model,
        budget or default_budget(scenario, len(missing), earlier_runs=len(done)),
        on_event,
    )
    async with asyncio.TaskGroup() as group:
        # Taking one run per strategy at a time lets every strategy's odds fill in evenly.
        tasks = {
            plan.id: group.create_task(simulation.execute(plan))
            for plan in sorted(missing, key=lambda plan: plan.position)
        }
    done |= {run_id: task.result() for run_id, task in tasks.items()}
    runs = [done[plan.id] for plan in plans]
    themes = await simulation.group(runs)
    advice = await simulation.advise(runs, themes)
    report = build_report(scenario, runs, themes, advice)
    await simulation.emit(SimulationFinished(report=report))
    return SimulationResult(runs, report, simulation.watch.reason, advice)


def _validate_run_count(runs_per_strategy: int) -> None:
    if not 1 <= runs_per_strategy <= MAX_RUNS_PER_STRATEGY:
        raise ValueError(f"runs_per_strategy must be between 1 and {MAX_RUNS_PER_STRATEGY}")


def _plan_runs(scenario: Scenario, runs_per_strategy: int, base_seed: int) -> list[_RunPlan]:
    plans: list[_RunPlan] = []
    slugs: set[str] = set()
    for position, strategy in enumerate(scenario.strategies):
        slug = _NON_SLUG.sub("-", strategy.name.lower()).strip("-")
        if not slug or slug in slugs:
            slug = f"s{position}"
        slugs.add(slug)
        for index in range(runs_per_strategy):
            # The seed decides who turns up, so every strategy meets the same people.
            plans.append(_RunPlan(f"{slug}-{index:03d}", strategy, base_seed + index, index))
    return plans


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
        self.watch = FailureWatch()
        self._playing: set[asyncio.Timeout] = set()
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
        found = await self._unless_it_fails(
            "grouping objections",
            lambda provider: group_objections(runs, provider, model=self._judge_model),
        )
        return found or []

    async def advise(self, runs: Sequence[Run], themes: Sequence[ObjectionTheme]) -> Advice | None:
        return await self._unless_it_fails(
            "finding advice",
            lambda provider: find_advice(
                self._scenario, runs, themes, provider, model=self._judge_model
            ),
        )

    async def _unless_it_fails[T](
        self, step: str, work: Callable[[Provider], Awaitable[T]]
    ) -> T | None:
        """The report is still useful without the last steps, so their failures are only logged."""
        if self.watch.reason is not None:
            return None
        try:
            return await work(MeteredProvider(self._provider, self._budget, self.watch.heard))
        except (BudgetExceeded, ProviderError) as exc:
            _logger.warning("%s failed: %s", step, exc)
        except Exception:
            _logger.exception("%s failed unexpectedly", step)
        return None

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
        provider = MeteredProvider(self._provider, self._budget, self.watch.heard)
        try:
            await self._play_unless_stopped(plan, run, provider)
        except (BudgetExceeded, GaveUp) as exc:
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
        self.watch.record(run)
        if self.watch.reason is not None:
            self._end_running_conversations()
        await self.emit(RunFinished(run=run))
        return run

    async def _play_unless_stopped(self, plan: _RunPlan, run: Run, provider: Provider) -> None:
        self.watch.check()
        # There is no deadline until the simulation gives up.
        deadline = asyncio.timeout(None)
        try:
            async with deadline:
                self._playing.add(deadline)
                await self._play(plan, run, provider)
        except TimeoutError:
            self.watch.check()
            raise
        finally:
            self._playing.discard(deadline)

    def _end_running_conversations(self) -> None:
        """They wait for the same model, which could take each of them several minutes."""
        now = asyncio.get_running_loop().time()
        for deadline in self._playing:
            deadline.reschedule(now)
        self._playing.clear()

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
        run.success, run.compromise = judge_result(self._scenario, judged.outcome_values)
        run.status = "completed"


def _finish(
    run: Run, status: Literal["failed", "extraction_failed", "aborted"], error: str
) -> None:
    run.status = status
    run.error = error
