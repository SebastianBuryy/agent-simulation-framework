"""What ends a simulation early: a spent budget, or conversations that keep failing."""

import time
from collections.abc import Callable, Sequence
from typing import Any

from convosim.models import Run, Usage
from convosim.providers.base import ChatMessage, Completion, Provider

MAX_RUNS_PER_STRATEGY = 100

# A server that is gone answers nobody. One that restarts is back within half a minute.
_SILENT_FAILURES = 2
_SILENCE_S = 30.0
# A server that does answer gets more chances to give a result.
_NO_RESULT_FAILURES = 10
_NO_RESULT_S = 60.0

_clock = time.monotonic


class BudgetExceeded(RuntimeError):
    """Raised when a simulation has used up its call or cost allowance."""


class GaveUp(RuntimeError):
    """Raised in place of starting a run once a simulation has stopped working."""


class Budget:
    """Shared call and cost allowance for one simulation.

    Methods are synchronous, so each check-and-increment is atomic under asyncio.
    """

    def __init__(self, *, max_calls: int, max_cost_usd: float | None = None) -> None:
        self._max_calls = max_calls
        self._max_cost_usd = max_cost_usd
        self._calls = 0
        self._cost_usd = 0.0

    @property
    def calls(self) -> int:
        return self._calls

    @property
    def cost_usd(self) -> float:
        return self._cost_usd

    def charge_call(self) -> None:
        """Reserves one provider call, or raises `BudgetExceeded` if none is left."""
        if self._calls >= self._max_calls:
            raise BudgetExceeded(f"call budget of {self._max_calls} exhausted")
        if self._max_cost_usd is not None and self._cost_usd >= self._max_cost_usd:
            raise BudgetExceeded(f"cost budget of ${self._max_cost_usd:.2f} exhausted")
        self._calls += 1

    def add_cost(self, usd: float) -> None:
        self._cost_usd += usd


class MeteredProvider:
    """Charges the budget for every completion and totals the usage of one run."""

    def __init__(self, provider: Provider, budget: Budget, on_reply: Callable[[], None]) -> None:
        self.config = provider.config
        self.usage = Usage()
        self._provider = provider
        self._budget = budget
        self._on_reply = on_reply

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        temperature: float = 0.8,
        json_schema: dict[str, Any] | None = None,
    ) -> Completion:
        self._budget.charge_call()
        completion = await self._provider.complete(
            messages, model=model, temperature=temperature, json_schema=json_schema
        )
        self._on_reply()
        cost = self.config.cost(completion.input_tokens, completion.output_tokens)
        self._budget.add_cost(cost)
        self.usage += Usage(
            calls=1,
            input_tokens=completion.input_tokens,
            output_tokens=completion.output_tokens,
            cost_usd=cost,
        )
        return completion

    async def aclose(self) -> None:
        await self._provider.aclose()


class FailureWatch:
    """Notices that a simulation has stopped working, for example because the server went away.

    It takes failures in a row and also some time. A short outage therefore costs a few
    conversations, and not all that are left.
    """

    def __init__(self) -> None:
        self.reason: str | None = None
        self._failures = 0
        self._has_result = False
        self._last_reply = self._last_result = _clock()

    def check(self) -> None:
        """Raises `GaveUp` if another run would only fail like the ones before it."""
        if self.reason is not None:
            raise GaveUp(self.reason)

    def heard(self) -> None:
        """Takes note that the model sent a reply."""
        self._last_reply = _clock()

    def record(self, run: Run) -> None:
        """Takes note of how a run ended."""
        if run.status == "aborted":
            return
        now = _clock()
        if self._shows_that_it_works(run):
            self._has_result = True
            self._failures = 0
            self._last_result = now
            return
        self._failures += 1
        if self.reason is None and (cause := self._cause(now)):
            self.reason = f"Stopped early, because {cause}. {run.error}"

    def _cause(self, now: float) -> str | None:
        silence = now - self._last_reply
        if self._failures >= _SILENT_FAILURES and silence >= _SILENCE_S:
            return f"no reply came for {silence:.0f} seconds"
        if self._failures >= _NO_RESULT_FAILURES and now - self._last_result >= _NO_RESULT_S:
            return f"{self._failures} conversations in a row failed"
        return None

    def _shows_that_it_works(self, run: Run) -> bool:
        # A judge that has given results before is allowed its unreadable replies. One that never
        # has may not be able to.
        return run.status == "completed" or (self._has_result and run.status == "extraction_failed")
