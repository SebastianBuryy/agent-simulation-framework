"""No finished conversation is lost when the database cannot be written for a while."""

import asyncio
import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
from convosim_api import runner, store
from convosim_api.store import Store
from fastapi import FastAPI

START = {"template_id": "salary_negotiation", "provider": "fake", "runs_per_strategy": 2}


@pytest.fixture(autouse=True)
def impatient(monkeypatch: pytest.MonkeyPatch) -> None:
    """Gives up on a locked file at once, so that a short lock does what a long one would."""
    monkeypatch.setattr(store, "BUSY_TIMEOUT_MS", 10)
    monkeypatch.setattr(runner, "SAVE_PAUSE_S", 0.3)


@contextmanager
def locked(tmp_path: Path) -> Iterator[None]:
    """Another program is writing to the database, such as a backup or a database viewer."""
    other = sqlite3.connect(tmp_path / "test.db", isolation_level=None)
    other.execute("BEGIN IMMEDIATE")
    try:
        yield
    finally:
        other.close()


async def start(http: httpx.AsyncClient) -> str:
    return (await http.post("/api/simulations", json=START)).json()["id"]


async def last_event(http: httpx.AsyncClient, simulation_id: str) -> dict[str, Any]:
    stream = await http.get(f"/api/simulations/{simulation_id}/events")
    return json.loads([line for line in stream.text.splitlines() if line][-1][len("data: ") :])


async def test_runs_that_finish_during_a_lock_are_saved_after_it(
    tmp_path: Path, http: httpx.AsyncClient
) -> None:
    simulation_id = await start(http)
    following = asyncio.create_task(last_event(http, simulation_id))
    with locked(tmp_path):
        await asyncio.sleep(0.4)
    simulation = (await following)["simulation"]
    assert (simulation["status"], simulation["runs_finished"]) == ("finished", 8)


async def test_the_end_waits_for_a_lock_to_go(
    tmp_path: Path, app: FastAPI, http: httpx.AsyncClient
) -> None:
    simulation_id = await start(http)
    live = app.state.runner._live[simulation_id]
    with locked(tmp_path):
        await live.conversations
        await asyncio.sleep(0.1)
    assert (await last_event(http, simulation_id))["simulation"]["runs_finished"] == 8


async def test_the_page_is_told_when_conversations_could_not_be_saved(
    app: FastAPI, http: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts: list[int] = []

    async def fail(*args: Any, **kwargs: Any) -> None:
        attempts.append(1)
        raise OSError("the disk is full")

    simulation_id = await start(http)
    monkeypatch.setattr(runner, "SAVE_PAUSE_S", 0)
    monkeypatch.setattr(Store, "add_runs", fail)
    monkeypatch.setattr(Store, "finish", fail)
    simulation = (await last_event(http, simulation_id))["simulation"]

    assert simulation["status"] == "failed"
    assert "could not be saved: 8." in simulation["error"]
    assert "the disk is full" in simulation["error"]
    assert len(attempts) == 8 + runner.SAVE_ATTEMPTS
    assert not app.state.runner.is_busy


async def test_a_locked_database_is_waited_for(app: FastAPI) -> None:
    async with app.state.store._engine.connect() as connection:
        waits = await connection.exec_driver_sql("PRAGMA busy_timeout")
        assert waits.scalar() == store.BUSY_TIMEOUT_MS
