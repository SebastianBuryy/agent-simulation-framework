"""Drives the HTTP API end to end with the fake provider and a temporary SQLite file."""

import asyncio
import json
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
from convosim_api.main import create_app
from convosim_api.settings import Settings

TRAIT_NAMES = {"warmth", "patience", "openness", "directness"}
START = {"template_id": "salary_negotiation", "provider": "fake", "runs_per_strategy": 2}


@asynccontextmanager
async def running_app(settings: Settings) -> AsyncGenerator[httpx.AsyncClient]:
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            yield client


def settings_for(tmp_path: Path, *, delay: float = 0.0) -> Settings:
    path = (tmp_path / "test.db").as_posix()
    return Settings(database_url=f"sqlite+aiosqlite:///{path}", fake_delay_s=delay)


@pytest.fixture
async def client(tmp_path: Path) -> AsyncIterator[httpx.AsyncClient]:
    async with running_app(settings_for(tmp_path)) as client:
        yield client


@pytest.fixture
async def slow_client(tmp_path: Path) -> AsyncIterator[httpx.AsyncClient]:
    async with running_app(settings_for(tmp_path, delay=0.02)) as client:
        yield client


async def start(client: httpx.AsyncClient, **overrides: Any) -> str:
    response = await client.post("/api/simulations", json={**START, **overrides})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def wait_until_done(client: httpx.AsyncClient, simulation_id: str) -> dict[str, Any]:
    for _ in range(500):
        body = (await client.get(f"/api/simulations/{simulation_id}")).json()
        if body["status"] != "running":
            return body
        await asyncio.sleep(0.01)
    raise AssertionError("the simulation never finished")


async def stream(client: httpx.AsyncClient, simulation_id: str) -> list[dict[str, Any]]:
    response = await client.get(f"/api/simulations/{simulation_id}/events")
    assert response.headers["content-type"].startswith("text/event-stream")
    lines = response.text.splitlines()
    return [json.loads(line.removeprefix("data: ")) for line in lines if line.startswith("data: ")]


async def test_templates_are_listed_with_their_people(client: httpx.AsyncClient) -> None:
    templates = (await client.get("/api/templates")).json()

    assert {t["id"] for t in templates} >= {"salary_negotiation", "layoff_notice"}
    assert all(t["protagonist"]["name"] and t["strategies"] for t in templates)


async def test_unknown_template_is_404(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/templates/nope")).status_code == 404


async def test_providers_report_readiness_without_leaking_keys(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "secret-value")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    response = await client.get("/api/providers")

    providers = {p["name"]: p for p in response.json()}
    assert providers["fake"]["ready"] is True
    assert providers["groq"]["ready"] is True
    assert providers["openrouter"]["ready"] is False
    assert "OPENROUTER_API_KEY" in providers["openrouter"]["problem"]
    assert "secret-value" not in response.text
    assert [name for name, p in providers.items() if p["recommended"]] == ["openrouter"]


async def test_simulation_runs_to_a_report(client: httpx.AsyncClient) -> None:
    simulation_id = await start(client)
    body = await wait_until_done(client, simulation_id)

    assert body["status"] == "finished"
    assert body["runs_total"] == body["runs_finished"] == 8
    assert len(body["report"]["strategies"]) == 4
    assert all(run["shape"] for run in body["runs"])
    assert all(run["turning_line"]["text"] for run in body["runs"])
    assert all(run["turning_line"]["speaker"] != "system" for run in body["runs"])
    assert all(run["moods"] for run in body["runs"])
    themes = body["report"]["objection_themes"]
    assert themes and {i for t in themes for i in t["run_ids"]} <= {r["id"] for r in body["runs"]}
    plan = body["report"]["plan"]
    assert [answer["concern"] for answer in plan["answers"]] == [t["label"] for t in themes[:4]]
    assert plan["openings"][0]["run_id"] in {r["id"] for r in body["runs"] if r["success"]}
    listed = (await client.get("/api/simulations")).json()
    assert [s["id"] for s in listed] == [simulation_id]
    for key, result in (("successes", "success"), ("compromises", "compromise")):
        expected = sum(run[result] is True for run in body["runs"])
        assert body[key] == listed[0][key] == expected


async def test_run_detail_has_the_transcript(client: httpx.AsyncClient) -> None:
    simulation_id = await start(client)
    body = await wait_until_done(client, simulation_id)
    run_id = body["runs"][0]["id"]

    run = (await client.get(f"/api/simulations/{simulation_id}/runs/{run_id}")).json()
    assert run["turns"][0]["speaker"] == "Alex"
    missing = await client.get(f"/api/simulations/{simulation_id}/runs/nope")
    assert missing.status_code == 404


async def test_parameters_are_applied_and_checked(client: httpx.AsyncClient) -> None:
    simulation_id = await start(client, parameters={"current_salary": 61000})
    body = (await client.get(f"/api/simulations/{simulation_id}")).json()
    assert "61000" in body["scenario"]["protagonist"]["private_brief"]
    await wait_until_done(client, simulation_id)

    bad = await client.post("/api/simulations", json={**START, "parameters": {"current_salary": 1}})
    assert bad.status_code == 422
    assert "current_salary" in bad.json()["detail"]


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"template_id": "nope"}, 404),
        ({"provider": "nope"}, 422),
        ({"runs_per_strategy": 101}, 422),
        ({"runs_per_strategy": 0}, 422),
        ({"max_cost_usd": -1}, 422),
    ],
)
async def test_bad_starts_are_rejected(
    client: httpx.AsyncClient, change: dict[str, Any], status: int
) -> None:
    response = await client.post("/api/simulations", json={**START, **change})
    assert response.status_code == status
    assert (await client.get("/api/simulations")).json() == []


async def test_events_replay_a_snapshot_then_follow_to_the_end(
    slow_client: httpx.AsyncClient,
) -> None:
    simulation_id = await start(slow_client, runs_per_strategy=1)
    events = await stream(slow_client, simulation_id)

    kinds = [event["type"] for event in events]
    assert kinds[0] == "snapshot"
    assert kinds[-1] == "finished"
    assert {"turn", "run_finished"} <= set(kinds)
    assert events[-1]["simulation"]["status"] == "finished"
    finished = [e for e in events if e["type"] == "run_finished"]
    assert len(finished) == 4
    assert finished[-1]["report"]["strategies"]


async def test_events_of_a_finished_simulation_end_at_once(client: httpx.AsyncClient) -> None:
    simulation_id = await start(client)
    await wait_until_done(client, simulation_id)

    kinds = [event["type"] for event in await stream(client, simulation_id)]
    assert kinds == ["snapshot", "finished"]


async def test_cancel_keeps_finished_runs(slow_client: httpx.AsyncClient) -> None:
    simulation_id = await start(slow_client, runs_per_strategy=10)
    for _ in range(500):
        body = (await slow_client.get(f"/api/simulations/{simulation_id}")).json()
        if body["runs_finished"]:
            break
        await asyncio.sleep(0.01)
    response = await slow_client.post(f"/api/simulations/{simulation_id}/cancel")

    assert response.json()["status"] == "cancelled"
    assert 0 < response.json()["runs_finished"] < 40
    again = await slow_client.post(f"/api/simulations/{simulation_id}/cancel")
    assert again.status_code == 409


async def test_a_deleted_simulation_leaves_nothing_behind(client: httpx.AsyncClient) -> None:
    simulation_id = await start(client)
    done = await wait_until_done(client, simulation_id)
    other_id = await start(client)
    await wait_until_done(client, other_id)
    url = f"/api/simulations/{simulation_id}"

    assert (await client.delete(url)).status_code == 204

    assert (await client.get(url)).status_code == 404
    assert (await client.get(f"{url}/runs/{done['runs'][0]['id']}")).status_code == 404
    assert (await client.delete(url)).status_code == 404
    left = (await client.get("/api/simulations")).json()
    assert [simulation["id"] for simulation in left] == [other_id]


async def test_a_running_simulation_is_not_deleted(slow_client: httpx.AsyncClient) -> None:
    simulation_id = await start(slow_client, runs_per_strategy=10)
    url = f"/api/simulations/{simulation_id}"
    assert (await slow_client.delete(url)).status_code == 409
    await slow_client.post(f"{url}/cancel")
    assert (await slow_client.delete(url)).status_code == 204


async def test_cancel_straight_after_starting(slow_client: httpx.AsyncClient) -> None:
    simulation_id = await start(slow_client)
    response = await slow_client.post(f"/api/simulations/{simulation_id}/cancel")
    assert response.json()["status"] == "cancelled"


async def test_only_one_simulation_runs_at_a_time(slow_client: httpx.AsyncClient) -> None:
    await start(slow_client)
    second = await slow_client.post("/api/simulations", json=START)
    assert second.status_code == 409


async def test_shutdown_marks_the_simulation_interrupted(tmp_path: Path) -> None:
    async with running_app(settings_for(tmp_path, delay=0.02)) as client:
        simulation_id = await start(client, runs_per_strategy=10)
        await asyncio.sleep(0.3)
    async with running_app(settings_for(tmp_path)) as client:
        body = (await client.get(f"/api/simulations/{simulation_id}")).json()
        assert body["status"] == "interrupted"


async def test_crashed_simulation_is_marked_on_startup(tmp_path: Path) -> None:
    settings = settings_for(tmp_path)
    async with running_app(settings) as client:
        simulation_id = await start(client)
        await wait_until_done(client, simulation_id)
    import sqlite3

    with sqlite3.connect(tmp_path / "test.db") as connection:
        connection.execute("UPDATE simulations SET status = 'running'")
    async with running_app(settings) as client:
        body = (await client.get(f"/api/simulations/{simulation_id}")).json()
        assert body["status"] == "interrupted"
        assert body["runs_finished"] == 8


async def test_foreign_hosts_are_refused(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/templates", headers={"host": "evil.example"})
    assert response.status_code == 400


async def test_estimate_scales_with_runs(client: httpx.AsyncClient) -> None:
    query = "template_id=salary_negotiation&provider=ollama&runs_per_strategy="
    ten = (await client.get(f"/api/estimate?{query}10")).json()
    five = (await client.get(f"/api/estimate?{query}5")).json()
    assert ten["runs"] == 40
    assert ten["seconds"] == pytest.approx(2 * five["seconds"])
    assert ten["cost_usd"] == 0


def test_the_web_client_schema_is_current(tmp_path: Path) -> None:
    schema = Path(__file__).parents[2] / "web" / "openapi.json"
    current = create_app(settings_for(tmp_path)).openapi()
    assert json.loads(schema.read_text(encoding="utf-8")) == json.loads(json.dumps(current)), (
        "Run `npm run api` in apps/web"
    )


async def describe(client: httpx.AsyncClient) -> dict[str, Any]:
    body = {"description": "My flatmate owes me money", "provider": "fake"}
    response = await client.post("/api/scenarios", json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def test_a_description_becomes_a_saved_scenario(client: httpx.AsyncClient) -> None:
    saved = await describe(client)
    assert saved["description"] == "My flatmate owes me money"
    # The scripted draft is made up from start to end.
    fields = [hint["field"] for hint in saved["hints"]]
    assert fields == ["counterparts.0.reason", "counterparts.0.worry"]
    tom = saved["scenario"]["counterparts"][0]
    assert tom["traits"]["warmth"] == {"low": 3, "high": 5}
    (listed,) = (await client.get("/api/scenarios")).json()
    assert (listed["id"], listed["title"]) == (saved["id"], saved["scenario"]["title"])
    assert (await client.get(f"/api/scenarios/{saved['id']}")).json() == saved


async def test_asks_about_a_description_before_it_is_drafted(client: httpx.AsyncClient) -> None:
    body = {"description": "My flatmate owes me money", "provider": "fake"}
    response = await client.post("/api/scenarios/questions", json=body)
    assert response.status_code == 200, response.text
    assert 3 <= len(response.json()) <= 5
    assert all(question.endswith("?") for question in response.json())


async def test_the_answers_are_kept_with_the_description(client: httpx.AsyncClient) -> None:
    answers = [
        {"question": "What has he said?", "answer": "That it was too much"},
        {"question": "What might worry him?", "answer": ""},
    ]
    body = {"description": "My flatmate owes me money", "provider": "fake", "answers": answers}
    response = await client.post("/api/scenarios", json=body)
    assert response.status_code == 201, response.text
    assert "That it was too much" in response.json()["description"]
    assert "What might worry him?" not in response.json()["description"]


async def test_edits_are_checked_and_come_back_with_hints(client: httpx.AsyncClient) -> None:
    saved = await describe(client)
    path = f"/api/scenarios/{saved['id']}"
    scenario = saved["scenario"]
    scenario["counterparts"][0] |= {"private_brief": "Be nice.", "reason": "", "worry": ""}
    edited = (await client.put(path, json={"scenario": scenario})).json()
    assert [hint["field"] for hint in edited["hints"]] == ["counterparts.0.private_brief"]

    scenario["counterparts"][0]["name"] = scenario["protagonist"]["name"]
    refused = await client.put(path, json={"scenario": scenario})
    assert refused.status_code == 422
    assert "names must be unique" in refused.json()["detail"]
    assert (await client.get(path)).json() == edited


async def test_a_broken_character_is_not_saved(client: httpx.AsyncClient) -> None:
    saved = await describe(client)
    path = f"/api/scenarios/{saved['id']}"
    half_an_emoji = json.dumps({"scenario": saved["scenario"] | {"title": "Rent \ud83d"}})
    refused = await client.put(
        path, content=half_an_emoji, headers={"content-type": "application/json"}
    )
    assert refused.status_code == 422
    assert "broken character" in refused.json()["detail"]
    assert (await client.get("/api/scenarios")).status_code == 200
    assert (await client.get(path)).json() == saved


async def test_own_scenario_can_be_run_and_then_deleted(client: httpx.AsyncClient) -> None:
    saved = await describe(client)
    query = {"scenario_id": saved["id"], "provider": "fake", "runs_per_strategy": 2}
    assert (await client.get("/api/estimate", params=query)).json()["runs"] == 4

    simulation_id = await start(client, template_id=None, scenario_id=saved["id"])
    done = await wait_until_done(client, simulation_id)
    assert done["scenario_id"] == saved["id"]
    assert all(3 <= run["traits"]["Tom"]["warmth"] <= 5 for run in done["runs"])

    assert (await client.delete(f"/api/scenarios/{saved['id']}")).status_code == 204
    assert (await client.get(f"/api/scenarios/{saved['id']}")).status_code == 404
    kept = (await client.get(f"/api/simulations/{simulation_id}")).json()
    assert kept["scenario_id"] is None
    assert kept["scenario"]["title"] == saved["scenario"]["title"]


async def test_a_run_needs_exactly_one_scenario(client: httpx.AsyncClient) -> None:
    for choice in ({"template_id": None}, {"scenario_id": "abc"}):
        response = await client.post("/api/simulations", json={**START, **choice})
        assert response.status_code == 422
    missing = {**START, "template_id": None, "scenario_id": "abc"}
    assert (await client.post("/api/simulations", json=missing)).status_code == 404


async def test_live_events_say_who_turned_up(client: httpx.AsyncClient) -> None:
    saved = await describe(client)
    simulation_id = await start(client, template_id=None, scenario_id=saved["id"])
    events = await stream(client, simulation_id)
    started = [event for event in events if event["type"] == "run_started"]
    seen = [run for run in events[0]["active"]] + started
    assert seen
    assert all(set(run["traits"]["Tom"]) == TRAIT_NAMES for run in seen)
