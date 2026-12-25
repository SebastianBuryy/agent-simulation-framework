"""Lets someone make up their mind before they speak.

Left to write their next line straight away, models are polite first and let the line decide. People
who had refused four times gave in only to end the argument, whatever their brief said.
"""

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from convosim.providers.base import ChatMessage

# Plain yes or no questions. On a scale from "not at all" to "completely", the local model answered
# "completely" 20 times and still refused.
_INSTRUCTIONS = (
    "Before you speak, settle for yourself where you stand. Return JSON with:\n"
    "- best_point: the best thing they have said or offered to you in the whole conversation, in a "
    "few words, or 'nothing'. A demand, a repetition or an argument that only matters to them is "
    "nothing.\n"
    "- reason_answered: true if that, or anything else they said, is a fair answer to the reason "
    "you gave for saying no. It does not have to be perfect.\n"
    "- worry_answered: true if anything they said or offered eases your real worry. It does not "
    "have to be perfect.\n"
    "- answer: {bar}\n"
    "- message: your next spoken message. It says what your answer says and does not give away "
    "more. If your answer is yes or a part of it, agree to it in plain words and say what decided "
    "it."
)
_STUBBORN = (
    "yes only if both are true, and what they offered is concrete. You are hard to convince. If "
    "one is true, a part of it at most. If neither is, no."
)
_ORDINARY = (
    "yes if both are true. If one is true, a part of it, or no with what still bothers you. If "
    "neither is, no."
)
_OPEN = (
    "yes if both are true, or if one is true and the other matters less to you. If neither is, no."
)
_ORDINARY_OPENNESS = 3


class Stance(BaseModel):
    """Where someone stands. Only `message` is said. The rest makes the message follow from it."""

    model_config = ConfigDict(extra="forbid")

    best_point: str
    reason_answered: bool
    worry_answered: bool
    answer: Literal["yes", "a part of it", "no"]
    message: str = Field(min_length=1)


def stance_instructions(openness: int | None) -> str:
    """What to settle before speaking. The less open someone is, the more a yes takes."""
    level = _ORDINARY_OPENNESS if openness is None else openness
    if level < _ORDINARY_OPENNESS:
        bar = _STUBBORN
    elif level > _ORDINARY_OPENNESS:
        bar = _OPEN
    else:
        bar = _ORDINARY
    return _INSTRUCTIONS.format(bar=bar)


def ask_for_stance(messages: Sequence[ChatMessage], openness: int | None) -> list[ChatMessage]:
    """Adds the instructions to the system message, which comes first."""
    system, *rest = messages
    content = f"{system['content']}\n\n{stance_instructions(openness)}"
    return [{"role": "system", "content": content}, *rest]
