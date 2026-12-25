"""Provider protocol and the types shared by every provider implementation."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol, TypedDict

from pydantic import BaseModel, Field

_LOCAL_CONCURRENCY = 2
_HOSTED_CONCURRENCY = 8


class ChatMessage(TypedDict):
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int
    output_tokens: int


class ProviderError(RuntimeError):
    """A provider failure whose message is safe to show to the user."""


class ProviderConfig(BaseModel):
    name: str
    kind: Literal["local", "hosted"]
    base_url: str
    model: str
    api_key_env: str | None = None
    max_concurrency: int | None = Field(default=None, ge=1)
    input_usd_per_mtok: float = 0.0
    output_usd_per_mtok: float = 0.0
    timeout_s: float = Field(default=120.0, gt=0)
    structured_output: Literal["json_schema", "json_object"] = "json_schema"
    reasoning_effort: Literal["none", "low", "medium", "high"] | None = None
    # Hosted servers set credit aside for the longest answer a request may get. Without a limit
    # that is the model's own, and a handful of requests at once use up a small balance.
    max_output_tokens: int | None = Field(default=None, ge=1)

    @property
    def concurrency(self) -> int:
        if self.max_concurrency is not None:
            return self.max_concurrency
        return _LOCAL_CONCURRENCY if self.kind == "local" else _HOSTED_CONCURRENCY

    @property
    def is_priced(self) -> bool:
        return self.input_usd_per_mtok > 0 or self.output_usd_per_mtok > 0

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return (
            input_tokens * self.input_usd_per_mtok + output_tokens * self.output_usd_per_mtok
        ) / 1_000_000


class Provider(Protocol):
    config: ProviderConfig

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        temperature: float = 0.8,
        json_schema: dict[str, Any] | None = None,
    ) -> Completion:
        """Returns one completion. A non-None `json_schema` requests structured output."""
        ...

    async def aclose(self) -> None:
        """Releases the provider's network resources."""
        ...
