"""Cuts conversations into exchanges and picks the ones worth repeating."""

import asyncio
from collections.abc import Sequence
from itertools import pairwise
from typing import Any, Literal, get_args

from pydantic import BaseModel, Field

from convosim.analysis.agreement import is_quoted
from convosim.conversation.cleaning import strip_reasoning
from convosim.conversation.prompts import SYSTEM_SPEAKER
from convosim.models import Run, Turn
from convosim.providers.base import ChatMessage, Provider

Change = Literal["agrees", "gives_ground", "no_change", "pushes_back"]

_MAX_ATTEMPTS = 3
# A short list, because the model mostly looks at the end of a long one.
_MAX_CHOICES = 8
MAX_CALLS_PER_CHOICE = _MAX_CHOICES + _MAX_ATTEMPTS
# Ollama gives each request 4096 tokens by default and silently cuts off the rest.
_MAX_WORDS = 1500

_CHECK_INSTRUCTIONS = (
    "{person} objected and got an answer. Did the answer help? Judge only by {person}'s last "
    "message. agrees: accepts or offers something. gives_ground: is clearly more willing than "
    "before. no_change: still asks, doubts or repeats the objection. pushes_back: is angrier or "
    "refuses."
)
_PICK_INSTRUCTIONS = (
    "exchange: its number.\n"
    "key: the one sentence of {me}'s message in that exchange that matters most, copied exactly. "
    "It must be something {me} says, not the others."
)
_CHECK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"change": {"type": "string", "enum": list(get_args(Change))}},
    "required": ["change"],
    "additionalProperties": False,
}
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


class _Check(BaseModel):
    change: Change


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


async def choose_exchange(
    exchanges: Sequence[Exchange],
    instructions: str,
    me: str,
    provider: Provider,
    model: str | None,
) -> Exchange | None:
    """The exchange that fits `instructions` best, or None when none of the first few helped.

    Makes at most `MAX_CALLS_PER_CHOICE` calls.
    """
    candidates = exchanges[:_MAX_CHOICES]
    slots = asyncio.Semaphore(provider.config.concurrency)
    helped = await asyncio.gather(*(_helped(e, provider, model, slots) for e in candidates))
    exchanges = [exchange for exchange, good in zip(candidates, helped, strict=True) if good]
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
        return chosen.model_copy(update={"key": pick.key.strip()})
    return None


async def _helped(
    exchange: Exchange, provider: Provider, model: str | None, slots: asyncio.Semaphore
) -> bool:
    """Whether they gave ground. Asked on its own, because a model is too kind about its pick."""
    before, said, reaction = exchange.before, exchange.said, exchange.reaction
    content = (
        f"{before.speaker}: {before.text}\n\nAnswer: {said.text}\n\n"
        f"{reaction.speaker}: {reaction.text}"
    )
    messages: list[ChatMessage] = [
        ChatMessage(role="system", content=_CHECK_INSTRUCTIONS.format(person=before.speaker)),
        ChatMessage(role="user", content=content),
    ]
    async with slots:
        completion = await provider.complete(
            messages, model=model, temperature=0.0, json_schema=_CHECK_SCHEMA
        )
    try:
        check = _Check.model_validate_json(strip_reasoning(completion.text).strip())
    except ValueError:
        return False
    return check.change in ("agrees", "gives_ground")


def spoken_turns(run: Run) -> list[Turn]:
    return [turn for turn in run.turns if turn.speaker != SYSTEM_SPEAKER]


def to_moment(run: Run, turn: Turn) -> Moment:
    return Moment(run_id=run.id, turn_index=turn.index, speaker=turn.speaker, text=turn.text)
