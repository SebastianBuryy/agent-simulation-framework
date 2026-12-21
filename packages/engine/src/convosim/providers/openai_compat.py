"""Provider for any OpenAI-compatible chat completions endpoint."""

import asyncio
import random
from collections.abc import Sequence
from typing import Any, cast

import httpx
import openai

from convosim.providers.base import ChatMessage, Completion, ProviderConfig, ProviderError

_MAX_ATTEMPTS = 4
_MAX_BACKOFF_S = 8.0
_RETRYABLE = (
    openai.RateLimitError,
    openai.InternalServerError,
    openai.APIConnectionError,
    openai.APITimeoutError,
)
_NO_KEY = "not-needed"

_sleep = asyncio.sleep


def _backoff_s(attempt: int) -> float:
    return min(_MAX_BACKOFF_S, 0.5 * 2**attempt) + random.uniform(0, 0.25)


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
            timeout=config.timeout_s,
            # The openai SDK annotates its own httpx fork, but accepts any httpx client.
            http_client=cast("Any", http_client),
        )
        self._semaphore = asyncio.Semaphore(config.concurrency)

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
        if json_schema is not None:
            response_format = {
                "type": "json_schema",
                "json_schema": {"name": "output", "schema": json_schema},
            }
        payload: Any = [dict(message) for message in messages]
        async with self._semaphore:
            for attempt in range(_MAX_ATTEMPTS):
                try:
                    response = await self._client.chat.completions.create(
                        model=model_name,
                        messages=payload,
                        temperature=temperature,
                        response_format=response_format,
                    )
                except _RETRYABLE as error:
                    if attempt == _MAX_ATTEMPTS - 1:
                        raise self._describe(error, model_name) from error
                    await _sleep(_backoff_s(attempt))
                except openai.OpenAIError as error:
                    raise self._describe(error, model_name) from error
                else:
                    return self._parse(response)
        raise AssertionError("unreachable")

    def _parse(self, response: Any) -> Completion:
        if not response.choices:
            raise ProviderError(f"Provider '{self.config.name}' returned no choices.")
        usage = response.usage
        return Completion(
            text=response.choices[0].message.content or "",
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
        )

    def _describe(self, error: openai.OpenAIError, model: str) -> ProviderError:
        name = self.config.name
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
            return ProviderError(
                f"Provider '{name}' kept rate limiting requests after {_MAX_ATTEMPTS} attempts. "
                "Lower its max_concurrency or try again later."
            )
        if isinstance(error, openai.APIStatusError):
            return ProviderError(
                f"Provider '{name}' returned HTTP {error.status_code}: {error.message}"
            )
        return ProviderError(f"Provider '{name}' failed: {error}")
