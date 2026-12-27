"""What the API needs to know about model providers beyond the engine's own configuration."""

import asyncio
import os
from collections.abc import Sequence
from typing import Any

import httpx
from convosim.models import Scenario
from convosim.providers.base import (
    ChatMessage,
    Completion,
    Provider,
    ProviderConfig,
)
from convosim.providers.fake import FAKE_CONFIG, FakeProvider
from convosim.providers.registry import create_provider, is_recommended
from convosim.stopping import MAX_RUNS_PER_STRATEGY

from convosim_api.schemas import Estimate, ProviderInfo

# Windows takes two seconds to report that nothing listens on a port.
_HEALTH_TIMEOUT = httpx.Timeout(2.0, connect=1.0)

# Averages over 204 calls of the salary template on Gemma 4 E4B (RTX 3070).
_INPUT_TOKENS_PER_CALL = 895
_OUTPUT_TOKENS_PER_CALL = 64
_LOCAL_SECONDS_PER_CALL = 0.85
_HOSTED_SECONDS_PER_CALL = 1.5


class _SlowFakeProvider(FakeProvider):
    def __init__(self, delay_s: float) -> None:
        super().__init__()
        self._delay_s = delay_s

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        temperature: float = 0.8,
        json_schema: dict[str, Any] | None = None,
    ) -> Completion:
        await asyncio.sleep(self._delay_s)
        return await super().complete(
            messages, model=model, temperature=temperature, json_schema=json_schema
        )


def is_fake(config: ProviderConfig) -> bool:
    return config.base_url == FAKE_CONFIG.base_url


def open_provider(config: ProviderConfig, *, fake_delay_s: float) -> Provider:
    return _SlowFakeProvider(fake_delay_s) if is_fake(config) else create_provider(config)


async def describe(config: ProviderConfig) -> ProviderInfo:
    """Describes a provider and whether a simulation could start on it now."""
    problem = await _find_problem(config)
    return ProviderInfo(
        name=config.name,
        model=config.model,
        kind=config.kind,
        recommended=is_recommended(config),
        ready=problem is None,
        problem=problem,
        max_runs_per_strategy=MAX_RUNS_PER_STRATEGY,
        is_priced=config.is_priced,
    )


async def _find_problem(config: ProviderConfig) -> str | None:
    if is_fake(config):
        return None
    if config.api_key_env and not os.environ.get(config.api_key_env):
        return f"Set the {config.api_key_env} environment variable and restart the app."
    if config.kind == "hosted":
        return None
    try:
        # Loading certificates takes 0.4 seconds, and a plain http address has no use for them.
        is_secure = config.base_url.lower().startswith("https:")
        async with httpx.AsyncClient(timeout=_HEALTH_TIMEOUT, verify=is_secure) as client:
            response = await client.get(f"{config.base_url.rstrip('/')}/models")
            response.raise_for_status()
            listed: list[dict[str, Any]] = response.json()["data"] or []
            models = {model["id"] for model in listed}
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return f"Nothing is answering at {config.base_url}. Start {config.name} and try again."
    if config.model not in models and f"{config.model}:latest" not in models:
        fix = f"Run: ollama pull {config.model}" if config.name == "ollama" else "Load it first."
        return f"The model {config.model} is not installed. {fix}"
    return None


def estimate(scenario: Scenario, config: ProviderConfig, runs: int) -> Estimate:
    """A rough upper estimate that assumes every conversation runs to its turn limit."""
    calls = runs * (scenario.limits.max_turns + 1)
    if is_fake(config):
        seconds = 0.0
    elif config.kind == "local":
        seconds = calls * _LOCAL_SECONDS_PER_CALL
    else:
        seconds = calls * _HOSTED_SECONDS_PER_CALL / config.concurrency
    cost = config.cost(calls * _INPUT_TOKENS_PER_CALL, calls * _OUTPUT_TOKENS_PER_CALL)
    known = config.is_priced or config.kind == "local"
    return Estimate(runs=runs, seconds=seconds, cost_usd=cost if known else None)
