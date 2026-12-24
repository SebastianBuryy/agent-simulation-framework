"""Whatever is sent, the answer says what is wrong with it. Nothing crashes."""

import httpx
import pytest

JSON = {"content-type": "application/json"}


def start(change: str) -> str:
    return '{"template_id": "salary_negotiation", "provider": "fake", ' + change + "}"


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/simulations", start('"max_cost_usd": NaN')),
        ("/api/simulations", start('"max_cost_usd": -Infinity')),
        ("/api/simulations", start('"runs_per_strategy": NaN')),
        ("/api/simulations", start('"runs_per_strategy": 1e999')),
        ("/api/simulations", start('"parameters": {"current_salary": "\\ud83d"}')),
        ("/api/simulations", start('"parameters": {"\\ud83d": 1}')),
        ("/api/simulations", '{"template_id": "\\ud83d", "provider": "fake"}'),
        ("/api/simulations", '{"scenario_id": "\\ud83d", "provider": "fake"}'),
        ("/api/simulations", '{"template_id": "salary_negotiation", "provider": "\\ud83d"}'),
        ("/api/scenarios", '{"description": "Rent \\ud83d", "provider": "fake"}'),
        ("/api/scenarios", '{"description": "Rent", "provider": "\\ud83d"}'),
        ("/api/scenarios", '"\\ud83d"'),
    ],
)
async def test_what_cannot_be_sent_back_is_refused(
    http: httpx.AsyncClient, path: str, body: str
) -> None:
    response = await http.post(path, content=body, headers=JSON)
    assert response.status_code == 422
    assert response.json()["detail"]
    assert (await http.get("/api/simulations")).json() == []


async def test_text_without_a_json_type_is_refused(http: httpx.AsyncClient) -> None:
    """Any web page can send this without asking the browser first."""
    for headers in ({}, {"content-type": "text/plain"}):
        response = await http.post("/api/simulations", content=start('"x": 1'), headers=headers)
        assert response.status_code == 422


@pytest.mark.parametrize("runs", ["0", "-5", "101", "9" * 400])
async def test_estimates_have_the_same_limits_as_starts(http: httpx.AsyncClient, runs: str) -> None:
    query = {"template_id": "salary_negotiation", "provider": "fake", "runs_per_strategy": runs}
    response = await http.get("/api/estimate", params=query)
    assert response.status_code == 422
    assert "1 to 100 runs" in response.json()["detail"]
