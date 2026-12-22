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
    template_id: Mapped[str]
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


class RunRow(Base):
    """One finished run. `data` holds the engine's `Run`, transcript included."""

    __tablename__ = "runs"

    simulation_id: Mapped[str] = mapped_column(
        ForeignKey("simulations.id", ondelete="CASCADE"), primary_key=True
    )
    id: Mapped[str] = mapped_column(primary_key=True)
    data: Mapped[dict[str, Any]]
