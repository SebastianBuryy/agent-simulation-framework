import asyncio
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from convosim.providers import base, openai_compat
from convosim.providers.base import ChatMessage, ProviderConfig, ProviderError
from convosim.providers.fake import FakeProvider, default_fake_responder
from convosim.providers.openai_compat import OpenAICompatProvider
from convosim.providers.registry import (
    BUILTIN_PROVIDERS,
    create_provider,
    is_recommended,
    load_provider_configs,
)

MESSAGES: list[ChatMessage] = [{"role": "user", "content": "hello"}]
OK_BODY = {
    "choices": [{"message": {"content": "hi"}}],
    "usage": {"prompt_tokens": 10, "completion_tokens": 2},
}

Handler = Callable[[httpx.Request], httpx.Response]


def make_provider(
    handler: Callable[[httpx.Request], object],
    config: ProviderConfig | None = None,
) -> OpenAICompatProvider:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))  # type: ignore[arg-type]
    return OpenAICompatProvider(config or BUILTIN_PROVIDERS["ollama"], http_client=client)


@pytest.fixture(autouse=True)
def no_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    async def instant(_: float) -> None:
        return None

    monkeypatch.setattr(openai_compat, "_sleep", instant)


async def test_complete_returns_text_and_usage() -> None:
    provider = make_provider(lambda _: httpx.Response(200, json=OK_BODY))
    completion = await provider.complete(MESSAGES)
    assert (completion.text, completion.input_tokens, completion.output_tokens) == ("hi", 10, 2)


async def test_missing_usage_counts_as_zero() -> None:
    body = {"choices": [{"message": {"content": "hi"}}]}
    provider = make_provider(lambda _: httpx.Response(200, json=body))
    completion = await provider.complete(MESSAGES)
    assert (completion.input_tokens, completion.output_tokens) == (0, 0)


async def test_json_schema_sent_as_response_format() -> None:
    schema = {"type": "object", "properties": {"a": {"type": "boolean"}}}
    seen: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=OK_BODY)

    await make_provider(handler).complete(MESSAGES, json_schema=schema)
    assert seen[0]["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "output", "schema": schema},
    }


async def test_json_object_mode_sends_schema_in_system_message() -> None:
    schema = {"type": "object", "properties": {"a": {"type": "boolean"}}}
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=OK_BODY)

    config = BUILTIN_PROVIDERS["ollama"].model_copy(update={"structured_output": "json_object"})
    messages: list[ChatMessage] = [
        {"role": "system", "content": "You are a judge."},
        {"role": "user", "content": "hello"},
    ]
    await make_provider(handler, config).complete(messages, json_schema=schema)

    body = seen[0]
    assert body["response_format"] == {"type": "json_object"}
    system = body["messages"][0]["content"]
    assert system.startswith("You are a judge.")
    assert json.dumps(schema, separators=(",", ":")) in system
    assert body["messages"][1] == {"role": "user", "content": "hello"}


async def test_json_object_mode_without_system_message_prepends_one() -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=OK_BODY)

    config = BUILTIN_PROVIDERS["groq"]
    await make_provider(handler, config).complete(MESSAGES, json_schema={"type": "object"})

    assert seen[0]["messages"][0]["role"] == "system"
    assert seen[0]["messages"][1] == {"role": "user", "content": "hello"}


async def test_json_object_mode_leaves_plain_requests_untouched() -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=OK_BODY)

    await make_provider(handler, BUILTIN_PROVIDERS["groq"]).complete(MESSAGES)

    assert "response_format" not in seen[0]
    assert seen[0]["messages"] == [{"role": "user", "content": "hello"}]


def test_structured_output_defaults_and_override(tmp_path: Path) -> None:
    configs = BUILTIN_PROVIDERS
    assert configs["ollama"].structured_output == "json_schema"
    assert configs["groq"].structured_output == "json_object"
    assert configs["openrouter"].structured_output == "json_schema"

    path = tmp_path / "convosim.toml"
    path.write_text('[providers.groq]\nstructured_output = "json_schema"\n', encoding="utf-8")
    assert load_provider_configs(path)["groq"].structured_output == "json_schema"


async def test_reasoning_effort_is_sent_when_configured() -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=OK_BODY)

    config = BUILTIN_PROVIDERS["ollama"].model_copy(update={"reasoning_effort": "low"})
    await make_provider(handler, config).complete(MESSAGES)

    assert seen[0]["reasoning_effort"] == "low"


def test_the_default_hosted_model_has_a_price_so_costs_can_be_capped() -> None:
    assert BUILTIN_PROVIDERS["openrouter"].is_priced


def test_only_the_hosted_model_we_tested_is_recommended() -> None:
    recommended = [name for name, config in BUILTIN_PROVIDERS.items() if is_recommended(config)]
    assert recommended == ["openrouter"]
    other = BUILTIN_PROVIDERS["openrouter"].model_copy(update={"model": "someone/else"})
    assert not is_recommended(other)


async def test_reasoning_effort_is_omitted_when_not_set() -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=OK_BODY)

    config = BUILTIN_PROVIDERS["openrouter"].model_copy(update={"reasoning_effort": None})
    await make_provider(handler, config).complete(MESSAGES)

    assert "reasoning_effort" not in seen[0]


@pytest.mark.parametrize(
    ("name", "limited"), [("openrouter", True), ("groq", True), ("ollama", False)]
)
async def test_hosted_answers_have_a_longest_length(name: str, limited: bool) -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=OK_BODY)

    config = BUILTIN_PROVIDERS[name]
    await make_provider(handler, config).complete(MESSAGES)

    assert ("max_tokens" in seen[0]) is limited
    assert seen[0].get("max_tokens") == config.max_output_tokens


def test_ollama_runs_without_reasoning_by_default() -> None:
    assert BUILTIN_PROVIDERS["ollama"].reasoning_effort == "none"


async def test_aclose_closes_the_http_client() -> None:
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200)))
    provider = OpenAICompatProvider(BUILTIN_PROVIDERS["ollama"], http_client=client)
    await provider.aclose()
    assert client.is_closed


async def test_fake_provider_aclose_is_a_no_op() -> None:
    await FakeProvider().aclose()


async def test_retries_429_then_succeeds() -> None:
    hits: list[int] = []

    def handler(_: httpx.Request) -> httpx.Response:
        hits.append(1)
        return httpx.Response(429 if len(hits) <= 2 else 200, json=OK_BODY)

    completion = await make_provider(handler).complete(MESSAGES)
    assert completion.text == "hi"
    assert len(hits) == 3


async def test_gives_up_after_4_attempts() -> None:
    hits: list[int] = []

    def handler(_: httpx.Request) -> httpx.Response:
        hits.append(1)
        return httpx.Response(503, json={"error": {"message": "overloaded"}})

    with pytest.raises(ProviderError):
        await make_provider(handler).complete(MESSAGES)
    assert len(hits) == 4


async def test_connection_error_message_is_actionable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(ProviderError) as local:
        await make_provider(handler).complete(MESSAGES)
    assert "Cannot reach provider 'ollama'" in str(local.value)
    assert "is Ollama running" in str(local.value)

    with pytest.raises(ProviderError) as hosted:
        await make_provider(handler, BUILTIN_PROVIDERS["groq"]).complete(MESSAGES)
    assert "check your network / base_url" in str(hosted.value)


async def test_timeout_is_reported_as_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    config = BUILTIN_PROVIDERS["ollama"].model_copy(update={"timeout_s": 30.0})
    with pytest.raises(ProviderError) as error:
        await make_provider(handler, config).complete(MESSAGES)
    assert str(error.value) == (
        "Provider 'ollama' timed out after 30s. "
        "Increase timeout_s in convosim.toml or use a smaller model."
    )


async def test_model_not_found_message() -> None:
    body = {"error": {"message": 'model "gemma4:e4b-it-qat" not found'}}
    provider = make_provider(lambda _: httpx.Response(404, json=body))
    with pytest.raises(ProviderError, match="ollama pull gemma4:e4b-it-qat"):
        await provider.complete(MESSAGES)


async def test_400_not_retried() -> None:
    hits: list[int] = []

    def handler(_: httpx.Request) -> httpx.Response:
        hits.append(1)
        return httpx.Response(400, json={"error": {"message": "bad request"}})

    with pytest.raises(ProviderError):
        await make_provider(handler).complete(MESSAGES)
    assert len(hits) == 1


async def test_concurrency_capped() -> None:
    config = BUILTIN_PROVIDERS["ollama"].model_copy(update={"max_concurrency": 2})
    in_flight = 0
    peak = 0
    release = asyncio.Event()

    async def handler(_: httpx.Request) -> httpx.Response:
        nonlocal in_flight, peak
        in_flight += 1
        peak = max(peak, in_flight)
        await release.wait()
        in_flight -= 1
        return httpx.Response(200, json=OK_BODY)

    provider = make_provider(handler, config)
    tasks = [asyncio.create_task(provider.complete(MESSAGES)) for _ in range(6)]
    await asyncio.sleep(0.05)
    release.set()
    await asyncio.gather(*tasks)
    assert peak == 2


def test_registry_overrides_from_toml(tmp_path: Path) -> None:
    path = tmp_path / "convosim.toml"
    path.write_text('[providers.ollama]\nmodel = "llama3.1:8b"\n', encoding="utf-8")
    configs = load_provider_configs(path)
    assert configs["ollama"].model == "llama3.1:8b"
    assert configs["ollama"].base_url == BUILTIN_PROVIDERS["ollama"].base_url
    assert "groq" in configs


def test_registry_adds_new_provider_from_toml(tmp_path: Path) -> None:
    path = tmp_path / "convosim.toml"
    path.write_text(
        '[providers.custom]\nkind = "hosted"\nbase_url = "http://x/v1"\nmodel = "m"\n',
        encoding="utf-8",
    )
    assert load_provider_configs(path)["custom"].name == "custom"


def test_registry_uses_env_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "other.toml"
    path.write_text('[providers.ollama]\nmodel = "from-env"\n', encoding="utf-8")
    monkeypatch.setenv("CONVOSIM_CONFIG", str(path))
    assert load_provider_configs()["ollama"].model == "from-env"


def test_missing_api_key_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(
        ProviderError,
        match=re.escape("Provider 'groq' needs the GROQ_API_KEY environment variable."),
    ):
        create_provider(BUILTIN_PROVIDERS["groq"])


def test_create_provider_fake() -> None:
    assert isinstance(create_provider(BUILTIN_PROVIDERS["fake"]), FakeProvider)


def test_concurrency_defaults() -> None:
    assert BUILTIN_PROVIDERS["ollama"].concurrency == 2
    assert BUILTIN_PROVIDERS["groq"].concurrency == 8


def test_ollama_gets_as_many_conversations_as_it_has_slots(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("OLLAMA_NUM_PARALLEL", "4")
    config_file = tmp_path / "convosim.toml"
    config_file.write_text("", encoding="utf-8")
    assert load_provider_configs(config_file)["ollama"].concurrency == 4

    config_file.write_text("[providers.ollama]\nmax_concurrency = 3\n", encoding="utf-8")
    assert load_provider_configs(config_file)["ollama"].concurrency == 3


@pytest.mark.parametrize("slots", ["", "0", "auto"])
def test_ollama_without_a_number_of_slots_keeps_the_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, slots: str
) -> None:
    monkeypatch.setenv("OLLAMA_NUM_PARALLEL", slots)
    config_file = tmp_path / "convosim.toml"
    config_file.write_text("", encoding="utf-8")
    assert load_provider_configs(config_file)["ollama"].concurrency == 2


def test_cost() -> None:
    config = BUILTIN_PROVIDERS["ollama"].model_copy(
        update={"input_usd_per_mtok": 0.05, "output_usd_per_mtok": 0.08}
    )
    assert config.cost(1_000_000, 500_000) == pytest.approx(0.09)
    assert base.ProviderConfig is ProviderConfig


def _schema() -> dict[str, object]:
    nullable = ["boolean", "null"]
    return {
        "type": "object",
        "properties": {
            "outcomes": {
                "type": "object",
                "properties": {
                    "agreed": {"type": nullable},
                    "pct": {"type": ["number", "null"]},
                    "kind": {"type": ["string", "null"], "enum": [None, "raise", "bonus"]},
                    "notes": {"type": ["string", "null"]},
                },
            },
            "turning_point": {"type": "string"},
            "objections": {"type": "array", "items": {"type": "string"}},
        },
    }


def test_fake_provider_json_matches_schema() -> None:
    raw = default_fake_responder(MESSAGES, None, _schema())
    data = json.loads(raw)
    assert set(data["outcomes"]) == {"agreed", "pct", "kind", "notes"}
    assert isinstance(data["outcomes"]["agreed"], bool)
    assert 5 <= data["outcomes"]["pct"] <= 20
    assert data["outcomes"]["kind"] in {"raise", "bonus"}
    assert data["outcomes"]["notes"] == "n/a"
    assert "turning_point" in data
    assert isinstance(data["objections"], list)


def test_fake_participant_ends_after_enough_turns() -> None:
    def transcript(turns: int) -> list[ChatMessage]:
        lines = "\n".join(f"Alex: line {i}" for i in range(turns))
        return [
            {"role": "system", "content": "You are Sam."},
            {"role": "user", "content": f"{lines}\n\nWrite Sam's next message."},
        ]

    assert "[CONVERSATION OVER]" not in default_fake_responder(transcript(2), None, None)
    assert default_fake_responder(transcript(6), None, None).endswith("[CONVERSATION OVER]")
    assert default_fake_responder(transcript(2), None, None) == default_fake_responder(
        transcript(2), None, None
    )


async def test_fake_provider_records_calls() -> None:
    provider = FakeProvider(lambda *_: "xxxxxxxx")
    completion = await provider.complete(MESSAGES, json_schema={"type": "object"})
    assert completion.text == "xxxxxxxx"
    assert completion.output_tokens == 2
    assert provider.calls == [(MESSAGES, {"type": "object"})]


@pytest.mark.parametrize("setting", ["max_concurrency = 0", "timeout_s = 0"])
def test_a_setting_that_could_never_work_is_refused(tmp_path: Path, setting: str) -> None:
    path = tmp_path / "convosim.toml"
    path.write_text(f"[providers.ollama]\n{setting}\n", encoding="utf-8")
    with pytest.raises(ProviderError, match=setting.split()[0]):
        load_provider_configs(path)


def test_ollama_is_reached_without_looking_up_localhost() -> None:
    # Windows tries IPv6 first for localhost, which delays every new connection.
    assert BUILTIN_PROVIDERS["ollama"].base_url == "http://127.0.0.1:11434/v1"
