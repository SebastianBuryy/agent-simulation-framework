"""Reads and writes scenarios and simulations. The only module that touches the database."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from alembic.util import CommandError
from convosim.analysis.advice import Advice
from convosim.analysis.report import build_report
from convosim.analysis.themes import ObjectionTheme
from convosim.builder import find_hints
from convosim.models import Run, Scenario
from sqlalchemy import delete, event, make_url, select, update
from sqlalchemy.exc import DatabaseError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from convosim_api.schemas import (
    PersonSummary,
    SavedScenario,
    ScenarioSummary,
    SimulationDetail,
    SimulationStatus,
    SimulationSummary,
    summarise_run,
)
from convosim_api.tables import RunRow, ScenarioRow, SimulationRow

_MIGRATIONS = Path(__file__).parent / "migrations"
_HISTORY_LIMIT = 50

# Whether the goal was met, and whether it was a compromise. Runs from before have no compromise.
type _Result = tuple[bool | None, bool | None]

# How long a write waits while another program has the database locked.
BUSY_TIMEOUT_MS = 30_000


class DatabaseUnusable(RuntimeError):
    """The app cannot use this database. The message tells the user why."""


def migrate(database_url: str) -> None:
    """Brings the database up to the latest schema, or raises `DatabaseUnusable`."""
    config = Config()
    config.set_main_option("script_location", str(_MIGRATIONS))
    config.attributes["database_url"] = database_url.replace("+aiosqlite", "")
    name = make_url(database_url).database
    try:
        command.upgrade(config, "head")
    except CommandError as error:
        raise DatabaseUnusable(
            f"The database {name} was last used by a newer version of the app. Update the app, "
            "or set CONVOSIM_DATABASE_URL to use another file."
        ) from error
    except DatabaseError as error:
        raise DatabaseUnusable(
            f"The database {name} cannot be used: {error.orig}. To use another file, set "
            "CONVOSIM_DATABASE_URL."
        ) from error


def now_utc() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Store:
    def __init__(self, database_url: str) -> None:
        self._engine = create_async_engine(database_url)
        if self._engine.dialect.name == "sqlite":
            event.listen(self._engine.sync_engine, "connect", _configure_sqlite)
        self._session = async_sessionmaker(self._engine, expire_on_commit=False)

    async def close(self) -> None:
        await self._engine.dispose()

    async def add(self, row: SimulationRow) -> None:
        async with self._session.begin() as session:
            session.add(row)

    async def add_runs(self, simulation_id: str, runs: Sequence[Run]) -> None:
        """Saves finished runs. Saving one again is harmless."""
        async with self._session.begin() as session:
            await _merge_runs(session, simulation_id, runs)

    async def resume(
        self,
        simulation_id: str,
        kept: Sequence[Run],
        *,
        runs_per_strategy: int,
        max_cost_usd: float | None,
    ) -> None:
        """Opens an ended simulation for more runs. Stored runs that are not in `kept` go."""
        dropped = RunRow.id.not_in([run.id for run in kept])
        async with self._session.begin() as session:
            await session.execute(
                delete(RunRow).where(RunRow.simulation_id == simulation_id, dropped)
            )
            await session.execute(
                update(SimulationRow)
                .where(SimulationRow.id == simulation_id)
                .values(
                    status="running",
                    error=None,
                    finished_at=None,
                    runs_per_strategy=runs_per_strategy,
                    max_cost_usd=max_cost_usd,
                )
            )

    async def finish(
        self,
        simulation_id: str,
        status: SimulationStatus,
        error: str | None = None,
        themes: Sequence[ObjectionTheme] = (),
        advice: Advice | None = None,
        unsaved: Sequence[Run] = (),
    ) -> None:
        """Saves how a simulation ended, together with any runs that are not stored yet."""
        async with self._session.begin() as session:
            await _merge_runs(session, simulation_id, unsaved)
            await session.execute(
                update(SimulationRow)
                .where(SimulationRow.id == simulation_id)
                .values(
                    status=status,
                    error=error,
                    finished_at=now_utc(),
                    objection_themes=[theme.model_dump() for theme in themes],
                    advice=advice.model_dump() if advice else None,
                )
            )

    async def mark_interrupted(self) -> None:
        """Closes simulations that a previous process left running."""
        async with self._session.begin() as session:
            await session.execute(
                update(SimulationRow)
                .where(SimulationRow.status == "running")
                .values(status="interrupted", finished_at=now_utc())
            )

    async def recent(self) -> list[SimulationSummary]:
        async with self._session() as session:
            rows = (
                await session.scalars(
                    select(SimulationRow)
                    .order_by(SimulationRow.created_at.desc())
                    .limit(_HISTORY_LIMIT)
                )
            ).all()
            columns = (
                RunRow.simulation_id,
                RunRow.data["success"].as_boolean(),
                RunRow.data["compromise"].as_boolean(),
            )
            ids = [row.id for row in rows]
            results = await session.execute(select(*columns).where(RunRow.simulation_id.in_(ids)))
            found: dict[str, list[_Result]] = {row.id: [] for row in rows}
            for simulation_id, success, compromise in results:
                found[simulation_id].append((success, compromise))
        return [SimulationSummary(**_summary(row, found[row.id])) for row in rows]

    async def get(self, simulation_id: str) -> SimulationDetail | None:
        async with self._session() as session:
            row = await session.get(SimulationRow, simulation_id)
            if row is None:
                return None
            query = select(RunRow.data).where(RunRow.simulation_id == simulation_id)
            found = (await session.scalars(query.order_by(RunRow.id))).all()
        runs = [Run.model_validate(data) for data in found]
        scenario = Scenario.model_validate(row.scenario)
        themes = [ObjectionTheme.model_validate(theme) for theme in row.objection_themes or ()]
        advice = Advice.model_validate(row.advice) if row.advice else None
        return SimulationDetail(
            **_summary(row, [(run.success, run.compromise) for run in runs]),
            scenario=scenario,
            max_cost_usd=row.max_cost_usd,
            error=row.error,
            runs=[summarise_run(run) for run in runs],
            report=build_report(scenario, runs, themes, advice),
        )

    async def get_run(self, simulation_id: str, run_id: str) -> Run | None:
        async with self._session() as session:
            row = await session.get(RunRow, (simulation_id, run_id))
        return Run.model_validate(row.data) if row else None

    async def get_runs(self, simulation_id: str) -> list[Run]:
        query = select(RunRow.data).where(RunRow.simulation_id == simulation_id)
        async with self._session() as session:
            return [Run.model_validate(data) for data in await session.scalars(query)]

    async def delete(self, simulation_id: str) -> None:
        """Deletes a simulation. The database deletes its runs with it."""
        async with self._session.begin() as session:
            await session.execute(delete(SimulationRow).where(SimulationRow.id == simulation_id))

    async def add_scenario(self, description: str, scenario: Scenario) -> SavedScenario:
        row = ScenarioRow(
            id=uuid.uuid4().hex[:12],
            description=description,
            scenario=scenario.model_dump(mode="json"),
            updated_at=now_utc(),
        )
        async with self._session.begin() as session:
            session.add(row)
        return _saved(row)

    async def scenarios(self) -> list[ScenarioSummary]:
        """The user's own scenarios, last edited first."""
        query = select(ScenarioRow).order_by(ScenarioRow.updated_at.desc())
        async with self._session() as session:
            rows = (await session.scalars(query)).all()
        return [_scenario_summary(row) for row in rows]

    async def get_scenario(self, scenario_id: str) -> SavedScenario | None:
        async with self._session() as session:
            row = await session.get(ScenarioRow, scenario_id)
        return _saved(row) if row else None

    async def update_scenario(self, scenario_id: str, scenario: Scenario) -> None:
        async with self._session.begin() as session:
            await session.execute(
                update(ScenarioRow)
                .where(ScenarioRow.id == scenario_id)
                .values(scenario=scenario.model_dump(mode="json"), updated_at=now_utc())
            )

    async def delete_scenario(self, scenario_id: str) -> None:
        async with self._session.begin() as session:
            await session.execute(
                update(SimulationRow)
                .where(SimulationRow.scenario_id == scenario_id)
                .values(scenario_id=None)
            )
            await session.execute(delete(ScenarioRow).where(ScenarioRow.id == scenario_id))


async def _merge_runs(session: AsyncSession, simulation_id: str, runs: Sequence[Run]) -> None:
    for run in runs:
        data = run.model_dump(mode="json")
        await session.merge(RunRow(simulation_id=simulation_id, id=run.id, data=data))


def _saved(row: ScenarioRow) -> SavedScenario:
    scenario = Scenario.model_validate(row.scenario)
    return SavedScenario(
        id=row.id, description=row.description, scenario=scenario, hints=find_hints(scenario)
    )


def _scenario_summary(row: ScenarioRow) -> ScenarioSummary:
    scenario = Scenario.model_validate(row.scenario)
    people = [PersonSummary(name=p.name, role=p.role) for p in scenario.participants()]
    return ScenarioSummary(
        id=row.id,
        title=scenario.title,
        protagonist=people[0],
        counterparts=people[1:],
        updated_at=row.updated_at.replace(tzinfo=UTC),
    )


def _summary(row: SimulationRow, results: Sequence[_Result]) -> dict[str, Any]:
    return {
        "id": row.id,
        "template_id": row.template_id,
        "scenario_id": row.scenario_id,
        "title": row.title,
        "provider": row.provider,
        "model": row.model,
        "status": row.status,
        "runs_per_strategy": row.runs_per_strategy,
        "runs_total": row.runs_per_strategy * len(row.scenario["strategies"]),
        "runs_finished": len(results),
        "runs_scored": sum(success is not None for success, _ in results),
        "successes": sum(success is True for success, _ in results),
        "compromises": sum(compromise is True for _, compromise in results),
        "created_at": row.created_at.replace(tzinfo=UTC),
        "finished_at": row.finished_at and row.finished_at.replace(tzinfo=UTC),
    }


def _configure_sqlite(connection: Any, _record: Any) -> None:
    cursor = connection.cursor()
    cursor.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.execute("PRAGMA journal_mode = WAL")
    # Overwrites what is deleted. Otherwise people's words stay in the file until it is reused.
    cursor.execute("PRAGMA secure_delete = ON")
    cursor.close()
