"""Runs simulations in the background and tells listeners what is happening."""

import asyncio
import logging
from collections.abc import AsyncGenerator, Sequence
from dataclasses import dataclass, field
from functools import partial

from convosim import simulation as engine
from convosim.analysis.advice import Advice
from convosim.analysis.report import build_report
from convosim.analysis.themes import ObjectionTheme
from convosim.models import Run, Scenario
from convosim.providers.base import Provider
from sqlalchemy.exc import DBAPIError

from convosim_api.schemas import (
    ActiveRun,
    FinishedEvent,
    RunFinishedEvent,
    RunStartedEvent,
    SimulationStatus,
    SnapshotEvent,
    StreamEvent,
    TurnEvent,
    summarise_run,
)
from convosim_api.store import Store

_logger = logging.getLogger(__name__)

# The database already waits for a lock to go. These are for what fails in spite of that.
SAVE_ATTEMPTS = 3
SAVE_PAUSE_S = 1.0


class AlreadyRunning(RuntimeError):
    """Raised when a simulation is started while another one is still running."""


@dataclass
class _Live:
    """What a running simulation keeps in memory for the people watching it."""

    scenario: Scenario
    active: dict[str, ActiveRun] = field(default_factory=dict[str, ActiveRun])
    finished: list[Run] = field(default_factory=list[Run])
    # Finished runs that are not in the database yet.
    unsaved: list[Run] = field(default_factory=list[Run])
    # Why the end could not be saved, for the people watching.
    problem: str | None = None
    listeners: set[asyncio.Queue[StreamEvent | None]] = field(
        default_factory=set[asyncio.Queue[StreamEvent | None]]
    )
    # Stopping cancels the conversations. The task that saves how they ended always completes.
    conversations: asyncio.Task[engine.SimulationResult] | None = None
    task: asyncio.Task[None] | None = None

    def publish(self, event: StreamEvent | None) -> None:
        for queue in self.listeners:
            queue.put_nowait(event)


class Runner:
    """Runs one simulation at a time, because they would compete for the same model."""

    def __init__(self, store: Store) -> None:
        self._store = store
        self._live: dict[str, _Live] = {}
        self._closing = False

    @property
    def is_busy(self) -> bool:
        return bool(self._live)

    def is_running(self, simulation_id: str) -> bool:
        return simulation_id in self._live

    def start(
        self,
        simulation_id: str,
        scenario: Scenario,
        provider: Provider,
        *,
        runs_per_strategy: int,
        max_cost_usd: float | None,
        earlier: Sequence[Run] = (),
    ) -> None:
        """Starts a stored simulation, or goes on with one that has `earlier` runs.

        Raises `AlreadyRunning` if another one is going.
        """
        if self.is_busy:
            raise AlreadyRunning
        live = self._live[simulation_id] = _Live(scenario, finished=list(earlier))
        budget = engine.default_budget(
            scenario,
            runs_per_strategy * len(scenario.strategies) - len(earlier),
            earlier_runs=len(earlier),
            max_cost_usd=max_cost_usd,
        )
        live.conversations = asyncio.create_task(
            engine.run_simulation(
                scenario,
                provider,
                runs_per_strategy=runs_per_strategy,
                earlier=earlier,
                budget=budget,
                on_event=partial(self._record, simulation_id, live),
            )
        )
        live.task = asyncio.create_task(
            self._save_end(simulation_id, live, live.conversations, provider)
        )

    async def cancel(self, simulation_id: str) -> bool:
        """Stops a simulation and waits for it to be saved. Returns False if it was not running."""
        live = self._live.get(simulation_id)
        if live is None or live.conversations is None or live.task is None:
            return False
        live.conversations.cancel()
        await asyncio.wait([live.task])
        return True

    async def close(self) -> None:
        self._closing = True
        for simulation_id in list(self._live):
            await self.cancel(simulation_id)

    async def events(self, simulation_id: str) -> AsyncGenerator[StreamEvent]:
        """Yields a snapshot, then every change until the simulation ends."""
        live = self._live.get(simulation_id)
        queue: asyncio.Queue[StreamEvent | None] = asyncio.Queue()
        if live is not None:
            live.listeners.add(queue)
        try:
            # Listening starts before the snapshot is read, so nothing falls between the two.
            detail = await self._store.get(simulation_id)
            if detail is None:
                return
            active = [run.model_copy(deep=True) for run in live.active.values()] if live else []
            yield SnapshotEvent(simulation=detail, active=active)
            while live is not None and (event := await queue.get()) is not None:
                yield event
            final = await self._store.get(simulation_id)
            if final is None:
                return
            if live is not None and live.problem is not None:
                final = final.model_copy(update={"status": "failed", "error": live.problem})
            yield FinishedEvent(simulation=final)
        finally:
            if live is not None:
                live.listeners.discard(queue)

    async def _save_end(
        self,
        simulation_id: str,
        live: _Live,
        conversations: asyncio.Task[engine.SimulationResult],
        provider: Provider,
    ) -> None:
        status: SimulationStatus = "finished"
        error: str | None = None
        themes: list[ObjectionTheme] = []
        advice: Advice | None = None
        try:
            result = await conversations
            themes, advice = result.report.objection_themes, result.advice
            if result.stopped_because:
                status, error = "failed", result.stopped_because
        except asyncio.CancelledError:
            status = "interrupted" if self._closing else "cancelled"
        except Exception as exc:
            _logger.exception("simulation %s failed", simulation_id)
            status, error = "failed", str(exc) or type(exc).__name__
        for attempt in range(SAVE_ATTEMPTS):
            if attempt:
                await asyncio.sleep(SAVE_PAUSE_S)
            try:
                await self._store.finish(simulation_id, status, error, themes, advice, live.unsaved)
                live.problem = None
                break
            except Exception as exc:
                _logger.exception("could not save how simulation %s ended", simulation_id)
                lost = f"Conversations that could not be saved: {len(live.unsaved)}. "
                live.problem = f"{lost if live.unsaved else ''}The database said: {_cause(exc)}"
        # If nothing helped, the next start of the app marks it as interrupted.
        del self._live[simulation_id]
        live.publish(None)
        await provider.aclose()

    async def _save_runs(self, simulation_id: str, live: _Live) -> None:
        """Saves what is waiting. What fails stays there for the next run or the end."""
        # Taken out first, because another run can finish in the meantime.
        runs, live.unsaved = live.unsaved, []
        saved = False
        try:
            await self._store.add_runs(simulation_id, runs)
            saved = True
        except Exception as exc:
            _logger.warning("could not save %s yet: %s", [run.id for run in runs], _cause(exc))
        finally:
            if not saved:
                live.unsaved = runs + live.unsaved

    async def _record(self, simulation_id: str, live: _Live, event: engine.SimulationEvent) -> None:
        match event:
            case engine.RunStarted():
                started = ActiveRun(
                    id=event.run_id, strategy=event.strategy, traits=event.traits, turns=[]
                )
                live.active[event.run_id] = started
                live.publish(
                    RunStartedEvent(
                        run_id=event.run_id, strategy=event.strategy, traits=event.traits
                    )
                )
            case engine.TurnEvent():
                live.active[event.run_id].turns.append(event.turn)
                live.publish(TurnEvent(run_id=event.run_id, turn=event.turn))
            case engine.RunFinished():
                live.unsaved.append(event.run)
                await self._save_runs(simulation_id, live)
                live.active.pop(event.run.id, None)
                live.finished.append(event.run)
                report = build_report(live.scenario, live.finished)
                live.publish(RunFinishedEvent(run=summarise_run(event.run), report=report))
            case engine.SimulationFinished():
                pass


def _cause(error: Exception) -> str:
    """The database's own words, without the SQL that SQLAlchemy adds."""
    return str(error.orig if isinstance(error, DBAPIError) else error)
