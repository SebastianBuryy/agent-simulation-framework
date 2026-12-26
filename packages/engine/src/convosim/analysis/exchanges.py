"""Cuts conversations into exchanges and picks the ones worth repeating."""

import asyncio
import re
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any, Literal

from pydantic import BaseModel, Field

from convosim.analysis.agreement import is_quoted
from convosim.conversation.cleaning import strip_reasoning
from convosim.conversation.prompts import SYSTEM_SPEAKER
from convosim.models import Run, Turn
from convosim.providers.base import ChatMessage, Provider

_MAX_ATTEMPTS = 3
# A short list, because the model mostly looks at the end of a long one.
_MAX_CHOICES = 8
# Ollama gives each request 4096 tokens by default and silently cuts off the rest.
_MAX_WORDS = 1500

# How many sentences may be put in front of a key that is not clear on its own.
_MAX_LEAD_IN = 2
_SENTENCE_START = re.compile(r"(?<=[.?!…])\s+")

_PICK_INSTRUCTIONS = (
    "exchange: its number.\n"
    "key: the one sentence of {me}'s message in that exchange that matters most, copied exactly. "
    "It must be something {me} says, not the others."
)
_PICK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"exchange": {"type": "integer"}, "key": {"type": "string"}},
    "required": ["exchange", "key"],
    "additionalProperties": False,
}


class Moment(BaseModel):
    """A message, and where to find it."""

    run_id: str
    turn_index: int
    speaker: str
    text: str


class Exchange(BaseModel):
    """What they said, what you answered and what they said to that."""

    before: Moment
    said: Moment
    reaction: Moment
    key: str
    """The sentence of `said` that mattered most."""


@dataclass(frozen=True)
class Check:
    """A question about one exchange, asked on its own. A model is too kind about its own pick."""

    question: str
    """`{person}` stands for whoever you answer in the exchange."""
    verdicts: tuple[str, ...]
    good: tuple[str, ...]
    reads: Literal["all", "first", "last"] = "all"
    """Which of the three messages it is about."""


_CLEAR = Check(
    question="Someone reads only this one sentence from a conversation. Can they tell what it is "
    "about? clear: it names the thing it talks about. unclear: it leans on a word such as it, "
    "that, they or those for something that is only named in another sentence.",
    verdicts=("clear", "unclear"),
    good=("clear",),
)


class _Verdict(BaseModel):
    verdict: str


class _Pick(BaseModel):
    exchange: int
    key: str = Field(min_length=1)


def find_exchanges(run: Run, me: str) -> list[Exchange]:
    """Every message of yours between two by the same person, who can show whether it helped."""
    spoken = spoken_turns(run)
    return [
        Exchange(
            before=to_moment(run, a), said=to_moment(run, b), reaction=to_moment(run, c), key=b.text
        )
        for (a, b), (_, c) in pairwise(pairwise(spoken))
        if b.speaker == me and a.speaker == c.speaker != me
    ]


def max_calls(checks: Sequence[Check]) -> int:
    """The most calls that one choice can take."""
    return _MAX_CHOICES * len(checks) + _MAX_ATTEMPTS + _MAX_LEAD_IN


async def choose_exchange(
    exchanges: Sequence[Exchange],
    instructions: str,
    me: str,
    checks: Sequence[Check],
    provider: Provider,
    model: str | None,
) -> Exchange | None:
    """The exchange that fits `instructions` best, or None when none of the first few pass `checks`.

    Makes at most `max_calls(checks)` calls.
    """
    candidates = exchanges[:_MAX_CHOICES]
    slots = asyncio.Semaphore(provider.config.concurrency)
    passed = await asyncio.gather(
        *(_passes(exchange, checks, provider, model, slots) for exchange in candidates)
    )
    exchanges = [exchange for exchange, good in zip(candidates, passed, strict=True) if good]
    blocks: list[str] = []
    words = 0
    for number, exchange in enumerate(exchanges):
        lines = (exchange.before, exchange.said, exchange.reaction)
        block = "\n".join([f"#{number}", *(f"{line.speaker}: {line.text}" for line in lines)])
        words += len(block.split())
        if words > _MAX_WORDS:
            break
        blocks.append(block)
    if not blocks:
        return None
    first: list[ChatMessage] = [
        ChatMessage(role="system", content=f"{instructions}\n{_PICK_INSTRUCTIONS.format(me=me)}"),
        ChatMessage(role="user", content="\n\n".join(blocks)),
    ]
    messages = first
    for _ in range(_MAX_ATTEMPTS):
        completion = await provider.complete(
            messages, model=model, temperature=0.0, json_schema=_PICK_SCHEMA
        )
        try:
            pick = _Pick.model_validate_json(strip_reasoning(completion.text).strip())
            if not 0 <= pick.exchange < len(blocks):
                raise ValueError(f"exchange: there is no #{pick.exchange}")
            chosen = exchanges[pick.exchange]
            if not is_quoted(pick.key, chosen.said.text):
                raise ValueError(
                    f"key: copy a sentence from what {chosen.said.speaker} says in #{pick.exchange}"
                )
        except ValueError as exc:
            messages = [
                *first,
                ChatMessage(role="assistant", content=completion.text),
                ChatMessage(role="user", content=f"Invalid: {exc}. Return corrected JSON only."),
            ]
            continue
        key = await _with_lead_in(pick.key.strip(), chosen.said.text, provider, model)
        return chosen.model_copy(update={"key": key})
    return None


async def _with_lead_in(key: str, text: str, provider: Provider, model: str | None) -> str:
    """Puts the sentences before `key` in front of it for as long as it is not clear without them.

    A question of its own, because the model picks unclear sentences even when told not to.
    """
    start = text.find(key)
    if start == -1:
        return key
    end = start + len(key)
    starts = [0, *(match.end() for match in _SENTENCE_START.finditer(text))]
    earlier = [position for position in starts if position < start]
    for position in earlier[: -_MAX_LEAD_IN - 1 : -1]:
        if await _is_good(_CLEAR, _CLEAR.question, text[start:end], provider, model):
            break
        start = position
    return text[start:end]


async def _passes(
    exchange: Exchange,
    checks: Sequence[Check],
    provider: Provider,
    model: str | None,
    slots: asyncio.Semaphore,
) -> bool:
    """Whether every check gets a good verdict. Stops at the first that does not."""
    before, said, reaction = exchange.before, exchange.said, exchange.reaction
    first = f"{before.speaker}: {before.text}"
    last = f"{reaction.speaker}: {reaction.text}"
    texts = {"first": first, "last": last, "all": f"{first}\n\nAnswer: {said.text}\n\n{last}"}
    for check in checks:
        question = check.question.format(person=before.speaker)
        async with slots:
            if not await _is_good(check, question, texts[check.reads], provider, model):
                return False
    return True


async def _is_good(
    check: Check, question: str, text: str, provider: Provider, model: str | None
) -> bool:
    messages: list[ChatMessage] = [
        ChatMessage(role="system", content=question),
        ChatMessage(role="user", content=text),
    ]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {"verdict": {"type": "string", "enum": list(check.verdicts)}},
        "required": ["verdict"],
        "additionalProperties": False,
    }
    completion = await provider.complete(messages, model=model, temperature=0.0, json_schema=schema)
    try:
        reply = _Verdict.model_validate_json(strip_reasoning(completion.text).strip())
    except ValueError:
        return False
    return reply.verdict in check.good


def spoken_turns(run: Run) -> list[Turn]:
    return [turn for turn in run.turns if turn.speaker != SYSTEM_SPEAKER]


def to_moment(run: Run, turn: Turn) -> Moment:
    return Moment(run_id=run.id, turn_index=turn.index, speaker=turn.speaker, text=turn.text)
