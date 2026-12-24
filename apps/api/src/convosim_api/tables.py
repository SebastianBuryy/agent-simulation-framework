"""Database tables."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON, list[Any]: JSON}  # noqa: RUF012


class SimulationRow(Base):
    """One simulation. `scenario` is a snapshot, so template edits never change old results."""

    __tablename__ = "simulations"

    id: Mapped[str] = mapped_column(primary_key=True)
    # A template's id, or "own:" and a name for a scenario the user made.
    template_id: Mapped[str]
    # Set when the scenario is one of the user's own, until they delete it.
    scenario_id: Mapped[str | None]
    title: Mapped[str]
    provider: Mapped[str]
    model: Mapped[str]
    status: Mapped[str] = mapped_column(index=True)
    runs_per_strategy: Mapped[int]
    max_cost_usd: Mapped[float | None]
    scenario: Mapped[dict[str, Any]]
    error: Mapped[str | None]
    # UTC. SQLite keeps no time zone, so values are stored without one.
    created_at: Mapped[datetime] = mapped_column(index=True)
    finished_at: Mapped[datetime | None]
    objection_themes: Mapped[list[Any] | None]
    advice: Mapped[dict[str, Any] | None]


class ScenarioRow(Base):
    """A scenario the user made, with the words it was drafted from."""

    __tablename__ = "scenarios"

    id: Mapped[str] = mapped_column(primary_key=True)
    description: Mapped[str]
    scenario: Mapped[dict[str, Any]]
    updated_at: Mapped[datetime] = mapped_column(index=True)


class RunRow(Base):
    """One finished run. `data` holds the engine's `Run`, transcript included."""

    __tablename__ = "runs"

    simulation_id: Mapped[str] = mapped_column(
        ForeignKey("simulations.id", ondelete="CASCADE"), primary_key=True
    )
    id: Mapped[str] = mapped_column(primary_key=True)
    data: Mapped[dict[str, Any]]
