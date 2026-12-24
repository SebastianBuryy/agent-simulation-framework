"""How simulations end, also when several things happen at once or something fails."""

import asyncio
from typing import Any

import httpx
import pytest
from convosim import stopping
from convosim.providers.base import ProviderError
from convosim.providers.fake import FakeProvider
from convosim_api import runner
from convosim_api.runner import Runner
from convosim_api.store import Store
from fastapi import FastAPI

START = {"template_id": "salary_negotiation", "provider": "fake", "runs_per_strategy": 5}


async def start(http: httpx.AsyncClient) -> str:
    response = await http.post("/api/simulations", json=START)
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def status(http: httpx.AsyncClient, simulation_id: str) -> str:
    return (await http.get(f"/api/simulations/{simulation_id}")).json()["status"]


async def test_stopping_again_while_the_end_is_being_saved(
    app: FastAPI, http: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    saving = asyncio.Event()
    finish = Store.finish

    async def finish_slowly(*args: Any) -> None:
        saving.set()
        await asyncio.sleep(0.05)
        await finish(*args)

    monkeypatch.setattr(Store, "finish", finish_slowly)
    simulations: Runner = app.state.runner
    simulation_id = await start(http)
    first = asyncio.create_task(simulations.cancel(simulation_id))
    await saving.wait()
    await simulations.cancel(simulation_id)
    await first

    assert await status(http, simulation_id) == "cancelled"
    assert not simulations.is_busy


async def test_a_failure_to_save_the_end_does_not_block_the_next_simulation(
    app: FastAPI, http: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail(*args: Any) -> None:
        raise OSError("the disk is full")

    simulation_id = await start(http)
    following = asyncio.create_task(http.get(f"/api/simulations/{simulation_id}/events"))
    await asyncio.sleep(0.05)
    with monkeypatch.context() as patch:
        patch.setattr(runner, "SAVE_PAUSE_S", 0)
        patch.setattr(Store, "finish", fail)
        await http.post(f"/api/simulations/{simulation_id}/cancel")

    assert (await asyncio.wait_for(following, 5)).status_code == 200
    await start(http)
    assert app.state.runner.is_busy


async def test_a_model_that_goes_away_is_the_reason_a_simulation_failed(
    app: FastAPI, http: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail(*_: Any, **__: Any) -> None:
        raise ProviderError("The model is gone.")

    monkeypatch.setattr(FakeProvider, "complete", fail)
    monkeypatch.setattr(stopping, "_SILENCE_S", 0.0)
    simulation_id = await start(http)
    simulations: Runner = app.state.runner
    async for _ in simulations.events(simulation_id):
        pass

    ended = (await http.get(f"/api/simulations/{simulation_id}")).json()
    assert ended["status"] == "failed"
    assert "The model is gone." in ended["error"]
    assert ended["runs_finished"] == ended["runs_total"]
    assert ended["runs_scored"] == 0


async def test_conversations_with_a_result_are_counted(
    app: FastAPI, http: httpx.AsyncClient
) -> None:
    simulation_id = await start(http)
    simulations: Runner = app.state.runner
    async for _ in simulations.events(simulation_id):
        pass

    ended = (await http.get(f"/api/simulations/{simulation_id}")).json()
    assert ended["runs_scored"] == sum(run["success"] is not None for run in ended["runs"]) > 0
