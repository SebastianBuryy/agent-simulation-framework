"""Provider for any OpenAI-compatible chat completions endpoint."""

import asyncio
import json
import math
import random
from collections.abc import Sequence
from typing import Any, cast

import httpx
import openai

from convosim.providers.base import ChatMessage, Completion, ProviderConfig, ProviderError

_MAX_ATTEMPTS = 4
# A request that ran out of time will probably do so again, and every attempt is a long wait.
_MAX_TIMEOUTS = 2
_MAX_BACKOFF_S = 8.0
# How often to come back to a busy server that says when to do so. A free tier may allow fewer
# requests a minute than there are conversations waiting for one.
_MAX_REFUSALS = 10
# Limits are usually counted per minute. A longer wait means the day's allowance is used up.
_MAX_REQUESTED_WAIT_S = 60.0
_REFUSAL_MARGIN_S = 2.0
_CONNECT_TIMEOUT_S = 10.0
_NO_KEY = "not-needed"

_sleep = asyncio.sleep


class _BadReply(Exception):
    """A successful response without a chat completion in it. The text says what the server did."""


_RETRYABLE = (
    openai.RateLimitError,
    openai.InternalServerError,
    openai.APIConnectionError,
    json.JSONDecodeError,
    _BadReply,
)


def _requested_wait_s(error: Exception) -> float | None:
    """The wait a busy server asked for, or None if it did not name a usable one."""
    if not isinstance(error, openai.APIStatusError):
        return None
    try:
        seconds = float(error.response.headers.get("retry-after", ""))
    except ValueError:
        return None
    return seconds if seconds >= 0 else None


class _Retries:
    """Decides how long one request waits after each failure, and when it gives up."""

    def __init__(self) -> None:
        self._failures = 0
        self._refusals = 0

    def wait_s(self, error: Exception) -> float | None:
        """Seconds to wait before the next attempt, or None if there should not be one."""
        if not isinstance(error, _RETRYABLE):
            return None
        requested = _requested_wait_s(error)
        if requested is not None:
            self._refusals += 1
            if self._refusals > _MAX_REFUSALS or requested > _MAX_REQUESTED_WAIT_S:
                return None
            # The margin allows for a wait that was rounded down. It shrinks with every refusal, so
            # that the request that has waited longest comes back first and none of them starves.
            return requested + _REFUSAL_MARGIN_S / self._refusals
        self._failures += 1
        most = _MAX_TIMEOUTS if isinstance(error, openai.APITimeoutError) else _MAX_ATTEMPTS
        if self._failures >= most:
            return None
        return min(_MAX_BACKOFF_S, 0.5 * 2 ** (self._failures - 1)) + random.uniform(0, 0.25)


def _unreadable(reason: object) -> str:
    return f"sent a reply that could not be read: {reason}. Check your network / base_url."


def _parse(response: Any) -> Completion:
    """Reads a reply. The SDK does not check its shape, so any part of it can be missing."""
    try:
        text = response.choices[0].message.content or ""
    except (AttributeError, IndexError, TypeError) as error:
        # OpenRouter reports the failure of a model this way.
        match getattr(response, "error", None):
            case {"message": str(message)}:
                raise _BadReply(f"reported an error: {message}") from error
            case _:
                raise _BadReply(_unreadable("it holds no message")) from error
    if not isinstance(text, str):
        raise _BadReply(_unreadable("the message is not text"))
    usage = getattr(response, "usage", None)
    return Completion(
        text=text,
        input_tokens=getattr(usage, "prompt_tokens", None) or 0,
        output_tokens=getattr(usage, "completion_tokens", None) or 0,
    )


def _with_schema_instruction(
    messages: list[dict[str, str]], json_schema: dict[str, Any]
) -> list[dict[str, str]]:
    """Describes the JSON shape in the system message, for servers without schema support."""
    instruction = (
        "Reply with a single JSON object that matches this JSON Schema: "
        f"{json.dumps(json_schema, separators=(',', ':'))}"
    )
    if messages and messages[0]["role"] == "system":
        first = {**messages[0], "content": f"{messages[0]['content']}\n\n{instruction}"}
        return [first, *messages[1:]]
    return [{"role": "system", "content": instruction}, *messages]


class OpenAICompatProvider:
    def __init__(
        self,
        config: ProviderConfig,
        *,
        api_key: str | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.config = config
        self._client = openai.AsyncOpenAI(
            base_url=config.base_url,
            api_key=api_key or _NO_KEY,
            max_retries=0,
            timeout=openai.Timeout(
                config.timeout_s, connect=min(_CONNECT_TIMEOUT_S, config.timeout_s)
            ),
            # The openai SDK annotates its own httpx fork, but accepts any httpx client.
            http_client=cast("Any", http_client),
        )
        self._semaphore = asyncio.Semaphore(config.concurrency)
        self._has_answered = False

    async def aclose(self) -> None:
        await self._client.close()

    def _response_format(self, json_schema: dict[str, Any]) -> dict[str, Any]:
        if self.config.structured_output == "json_object":
            return {"type": "json_object"}
        return {"type": "json_schema", "json_schema": {"name": "output", "schema": json_schema}}

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        temperature: float = 0.8,
        json_schema: dict[str, Any] | None = None,
    ) -> Completion:
        model_name = model or self.config.model
        response_format: Any = openai.NOT_GIVEN
        reasoning_effort: Any = self.config.reasoning_effort or openai.NOT_GIVEN
        payload: Any = [dict(message) for message in messages]
        if json_schema is not None:
            response_format = self._response_format(json_schema)
            if self.config.structured_output == "json_object":
                payload = _with_schema_instruction(payload, json_schema)
        retries = _Retries()
        async with self._semaphore:
            for _ in range(_MAX_ATTEMPTS + _MAX_REFUSALS):
                try:
                    response = await self._client.chat.completions.create(
                        model=model_name,
                        messages=payload,
                        temperature=temperature,
                        response_format=response_format,
                        reasoning_effort=reasoning_effort,
                        max_tokens=self.config.max_output_tokens or openai.omit,
                    )
                    self._has_answered = True
                    return _parse(response)
                except (openai.OpenAIError, json.JSONDecodeError, _BadReply) as error:
                    wait = None if self._is_not_running(error) else retries.wait_s(error)
                    if wait is None:
                        raise self._describe(error, model_name) from error
                    await _sleep(wait)
        raise AssertionError("unreachable")

    def _is_not_running(self, error: Exception) -> bool:
        """Whether a local server was never started. One that has answered may be restarting."""
        return (
            self.config.kind == "local"
            and not self._has_answered
            and isinstance(error, openai.APIConnectionError)
            and not isinstance(error, openai.APITimeoutError)
        )

    def _describe(self, error: Exception, model: str) -> ProviderError:
        name = self.config.name
        if isinstance(error, _BadReply):
            return ProviderError(f"Provider '{name}' {error}")
        if isinstance(error, json.JSONDecodeError):
            return ProviderError(f"Provider '{name}' {_unreadable(error)}")
        if isinstance(error, openai.APITimeoutError):
            return ProviderError(
                f"Provider '{name}' timed out after {self.config.timeout_s:g}s. "
                "Increase timeout_s in convosim.toml or use a smaller model."
            )
        if isinstance(error, openai.APIConnectionError):
            hint = (
                "is Ollama running?"
                if name == "ollama"
                else "is the server running?"
                if self.config.kind == "local"
                else "check your network / base_url."
            )
            return ProviderError(
                f"Cannot reach provider '{name}' at {self.config.base_url}: {hint}"
            )
        if isinstance(error, openai.NotFoundError):
            if name == "ollama":
                return ProviderError(
                    f"Model '{model}' was not found on provider 'ollama'. "
                    f"Run `ollama pull {model}` and try again."
                )
            return ProviderError(
                f"Provider '{name}' could not find model '{model}': {error.message}"
            )
        if isinstance(error, openai.RateLimitError):
            requested = _requested_wait_s(error)
            if requested is not None and requested > _MAX_REQUESTED_WAIT_S:
                return ProviderError(
                    f"Provider '{name}' is rate limiting requests and asks to wait "
                    f"{math.ceil(requested / 60)} minutes. Try again later."
                )
            return ProviderError(
                f"Provider '{name}' kept rate limiting requests. "
                "Lower its max_concurrency or try again later."
            )
        if isinstance(error, openai.APIStatusError):
            return ProviderError(
                f"Provider '{name}' returned HTTP {error.status_code}: {error.message}"
            )
        return ProviderError(f"Provider '{name}' failed: {error}")
