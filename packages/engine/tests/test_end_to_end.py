"""Runs the salary template through the real OpenAI-compatible provider over a mock transport."""

import json

import httpx
from convosim.conversation.belief import Reading
from convosim.providers.openai_compat import OpenAICompatProvider
from convosim.providers.registry import BUILTIN_PROVIDERS
from convosim.scenario_io import resolve_parameters
from convosim.simulation import run_simulation
from convosim.templates import load_template

JUDGE_REPLY = {
    "final_proposal": {
        "terms": "A 14% raise",
        "proposal_turn": 0,
        "reply": "accepted",
        "reply_turn": 1,
        "reply_quote": "That works for me",
    },
    "outcomes": {
        "agreement_reached": True,
        "final_raise_percent": {"figure": 79800, "kind": "new_total"},
        "deal_type": "raise",
        "relationship_tone": "positive",
    },
    "turning_point": None,
    "objections": ["Budget is tight"],
}


def _completion(content: str) -> httpx.Response:
    body = {
        "choices": [{"message": {"content": content}}],
        "usage": {"prompt_tokens": 120, "completion_tokens": 30},
    }
    return httpx.Response(200, json=body)


WON_OVER = dict.fromkeys(Reading.model_fields, True) | {"only_pushes": False}


def _handler(request: httpx.Request) -> httpx.Response:
    body = request.content.decode()
    if "only_pushes" in body:
        return _completion(json.dumps(WON_OVER))
    if "response_format" in json.loads(body):
        return _completion(json.dumps(JUDGE_REPLY))
    if "Write Alex's next message" in body:
        return _completion("Could we agree on a 14% raise?")
    return _completion("That works for me, thank you. [CONVERSATION OVER]")


async def test_salary_template_runs_through_the_openai_provider() -> None:
    client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))  # type: ignore[arg-type]
    provider = OpenAICompatProvider(BUILTIN_PROVIDERS["ollama"], http_client=client)
    scenario = resolve_parameters(load_template("salary_negotiation"), {})

    try:
        result = await run_simulation(scenario, provider, runs_per_strategy=2)
    finally:
        await provider.aclose()

    assert len(result.runs) == 8
    assert all(run.status == "completed" for run in result.runs)
    assert all(run.success is True for run in result.runs)
    assert result.report.usage.calls > 0
    assert result.report.usage.input_tokens > 0
    assert all(run.usage.output_tokens > 0 for run in result.runs)
