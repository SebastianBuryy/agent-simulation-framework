"""Adding conversations to a simulation that has ended."""

import asyncio
from typing import Any

import httpx
import pytest
from convosim.providers.base import ProviderError
from convosim.providers.fake import FAKE_CONFIG, FakeProvider
from convosim_api import lookup
from convosim_api.runner import Runner
from fastapi import FastAPI

START = {"template_id": "salary_negotiation", "provider": "fake", "runs_per_strategy": 2}
APPROACHES = 4


async def start(http: httpx.AsyncClient) -> str:
    response = await http.post("/api/simulations", json=START)
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def ended(app: FastAPI, http: httpx.AsyncClient, simulation_id: str) -> dict[str, Any]:
    simulations: Runner = app.state.runner
    async for _ in simulations.events(simulation_id):
        pass
    return (await http.get(f"/api/simulations/{simulation_id}")).json()


async def more(http: httpx.AsyncClient, simulation_id: str, runs: int) -> httpx.Response:
    return await http.post(
        f"/api/simulations/{simulation_id}/more", json={"runs_per_strategy": runs}
    )


async def test_new_conversations_join_the_old_ones(app: FastAPI, http: httpx.AsyncClient) -> None:
    simulation_id = await start(http)
    before = await ended(app, http, simulation_id)

    response = await more(http, simulation_id, 3)

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "running"
    assert response.json()["runs_total"] == 3 * APPROACHES
    assert response.json()["runs_finished"] == 2 * APPROACHES
    after = await ended(app, http, simulation_id)
    assert after["status"] == "finished"
    assert after["runs_finished"] == 3 * APPROACHES
    assert [run for run in after["runs"] if run in before["runs"]] == before["runs"]
    assert {s["runs_scored"] for s in after["report"]["strategies"]} == {3}


async def test_the_live_report_counts_the_old_conversations(
    app: FastAPI, http: httpx.AsyncClient
) -> None:
    simulation_id = await start(http)
    await ended(app, http, simulation_id)
    await more(http, simulation_id, 3)

    simulations: Runner = app.state.runner
    totals = [
        sum(strategy.runs_total for strategy in event.report.strategies)
        async for event in simulations.events(simulation_id)
        if event.type == "run_finished"
    ]

    assert totals and min(totals) > 2 * APPROACHES


async def test_a_stopped_simulation_can_be_completed(app: FastAPI, http: httpx.AsyncClient) -> None:
    simulation_id = await start(http)
    await http.post(f"/api/simulations/{simulation_id}/cancel")

    assert (await more(http, simulation_id, 2)).status_code == 200

    after = await ended(app, http, simulation_id)
    assert after["status"] == "finished"
    assert after["runs_scored"] == 2 * APPROACHES


async def test_conversations_that_broke_off_are_played_again(
    app: FastAPI, http: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail(*_: Any, **__: Any) -> None:
        raise ProviderError("The model is gone.")

    with monkeypatch.context() as patch:
        patch.setattr(FakeProvider, "complete", fail)
        simulation_id = await start(http)
        assert (await ended(app, http, simulation_id))["runs_scored"] == 0

    response = await more(http, simulation_id, 2)

    assert response.json()["runs_finished"] == 0
    assert response.json()["error"] is None
    assert (await ended(app, http, simulation_id))["runs_scored"] == 2 * APPROACHES


async def test_there_has_to_be_something_to_add(app: FastAPI, http: httpx.AsyncClient) -> None:
    simulation_id = await start(http)
    await ended(app, http, simulation_id)

    same = await more(http, simulation_id, 2)
    fewer = await more(http, simulation_id, 1)
    too_many = await more(http, simulation_id, 101)

    assert (same.status_code, fewer.status_code, too_many.status_code) == (422, 422, 422)
    assert "already has 2" in same.json()["detail"]
    assert "1 to 100 runs" in too_many.json()["detail"]
    assert (await http.get(f"/api/simulations/{simulation_id}")).json()["status"] == "finished"


async def test_results_of_two_models_are_not_mixed(
    app: FastAPI, http: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    simulation_id = await start(http)
    await ended(app, http, simulation_id)
    other = FAKE_CONFIG.model_copy(update={"model": "another-model"})
    monkeypatch.setattr(lookup, "load_provider_configs", lambda: {"fake": other})

    response = await more(http, simulation_id, 3)

    assert response.status_code == 409
    assert "another-model" in response.json()["detail"]


async def test_one_at_a_time(app: FastAPI, http: httpx.AsyncClient) -> None:
    first = await start(http)
    await ended(app, http, first)
    second = await start(http)

    assert (await more(http, first, 3)).status_code == 409
    assert (await more(http, second, 3)).status_code == 409
    assert (await more(http, "nope", 3)).status_code == 404


async def test_two_requests_at_once_add_the_conversations_once(
    app: FastAPI, http: httpx.AsyncClient
) -> None:
    simulation_id = await start(http)
    await ended(app, http, simulation_id)

    responses = await asyncio.gather(*(more(http, simulation_id, 3) for _ in range(2)))

    assert sorted(response.status_code for response in responses) == [200, 409]
    assert (await ended(app, http, simulation_id))["runs_finished"] == 3 * APPROACHES


async def test_the_estimate_counts_only_what_is_missing(
    app: FastAPI, http: httpx.AsyncClient
) -> None:
    simulation_id = await start(http)
    await ended(app, http, simulation_id)

    url = f"/api/simulations/{simulation_id}/more"
    response = await http.get(url, params={"runs_per_strategy": 5})

    assert response.json()["runs"] == 3 * APPROACHES
