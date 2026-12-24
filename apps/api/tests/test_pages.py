"""Pages that load, follow a simulation and leave."""

import asyncio

import httpx
import pytest
from convosim_api import routes
from convosim_api.runner import Runner
from fastapi import FastAPI

START = {"template_id": "salary_negotiation", "provider": "fake", "runs_per_strategy": 5}


async def test_a_page_that_leaves_as_an_event_arrives_stops_listening(
    app: FastAPI, http: httpx.AsyncClient
) -> None:
    runner: Runner = app.state.runner
    simulation_id = (await http.post("/api/simulations", json=START)).json()["id"]
    live = runner._live[simulation_id]
    events = runner.events(simulation_id)
    stream = routes._server_sent(events)
    await anext(stream)
    waiting = asyncio.ensure_future(anext(stream))
    await asyncio.sleep(0)
    (queue,) = live.listeners
    # The event has been taken from the queue, but the page leaves before it is sent.
    while not live.active or queue.empty():  # noqa: ASYNC110 (the exact moment matters)
        await asyncio.sleep(0)
    await asyncio.sleep(0)
    waiting.cancel()
    await asyncio.wait([waiting])
    await asyncio.sleep(0.01)

    # `events` is still referenced here, so nothing is left to the garbage collector.
    assert events is not None
    assert live.listeners == set()


async def test_templates_are_read_once(
    http: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = await http.get("/api/templates")
    monkeypatch.setattr(routes, "list_templates", lambda: pytest.fail("read again"))
    assert (await http.get("/api/templates")).json() == first.json()
