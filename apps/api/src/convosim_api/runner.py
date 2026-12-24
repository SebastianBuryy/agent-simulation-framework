"""Runs simulations in the background and tells listeners what is happening."""

import asyncio
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from functools import partial

from convosim import simulation as engine
from convosim.analysis.report import build_report
from convosim.analysis.themes import ObjectionTheme
from convosim.models import Run, Scenario
from convosim.providers.base import Provider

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


class AlreadyRunning(RuntimeError):
    """Raised when a simulation is started while another one is still running."""


@dataclass
class _Live:
    """What a running simulation keeps in memory for the people watching it."""

    scenario: Scenario
    active: dict[str, ActiveRun] = field(default_factory=dict[str, ActiveRun])
    finished: list[Run] = field(default_factory=list[Run])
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

    def start(
        self,
        simulation_id: str,
        scenario: Scenario,
        provider: Provider,
        *,
        runs_per_strategy: int,
        max_cost_usd: float | None,
    ) -> None:
        """Starts a stored simulation. Raises `AlreadyRunning` if another one is going."""
        if self.is_busy:
            raise AlreadyRunning
        live = self._live[simulation_id] = _Live(scenario)
        budget = engine.default_budget(
            scenario, runs_per_strategy * len(scenario.strategies), max_cost_usd=max_cost_usd
        )
        live.conversations = asyncio.create_task(
            engine.run_simulation(
                scenario,
                provider,
                runs_per_strategy=runs_per_strategy,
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

    async def events(self, simulation_id: str) -> AsyncIterator[StreamEvent]:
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
            if final is not None:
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
        try:
            themes = (await conversations).report.objection_themes
        except asyncio.CancelledError:
            status = "interrupted" if self._closing else "cancelled"
        except Exception as exc:
            _logger.exception("simulation %s failed", simulation_id)
            status, error = "failed", str(exc) or type(exc).__name__
        try:
            await self._store.finish(simulation_id, status, error, themes)
        except Exception:
            # The next start of the app marks it as interrupted. Until then others can still run.
            _logger.exception("could not save how simulation %s ended", simulation_id)
        del self._live[simulation_id]
        live.publish(None)
        await provider.aclose()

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
                await self._store.add_run(simulation_id, event.run)
                live.active.pop(event.run.id, None)
                live.finished.append(event.run)
                report = build_report(live.scenario, live.finished)
                live.publish(RunFinishedEvent(run=summarise_run(event.run), report=report))
            case engine.SimulationFinished():
                pass
