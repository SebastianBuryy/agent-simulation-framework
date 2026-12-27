"""How far someone has come round, and what that makes them do next.

Models cannot be relied on for this. Some give in to be polite, others say no until the messages run
out, and none of them remembers progress. So a model only reads each new message, with yes or no
questions, and code keeps the score and decides. That works the same with a small model and a large
one. The idea comes from simulated clients in counselling research, which keep the state of mind
apart from the words (arXiv 2502.02802).
"""

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict

Move = Literal["object", "open_up", "still_against", "offer_a_part", "agree", "keep_to_it", "leave"]

# Points for taking in a reason and for answering it. A reason or a worry has three at most.
_UNDERSTOOD, _ANSWERED, _MOST = 1, 2, 3
# Nobody is won over by a single message, however good it is.
_MOST_AT_ONCE = 2
# Pressure takes a point each time, even next to a good argument. Listening gives it back.
_MOST_PRESSURE = 3
# The points it takes to win someone over, out of six, by how open they are.
_NEEDED = {1: 6, 2: 5, 3: 4, 4: 3, 5: 3}
# How many messages in a row may bring nothing new, by how patient they are.
_WAITS = {1: 2, 2: 3, 3: 3, 4: 4, 5: 4}


class Reading(BaseModel):
    """What a new message does for the person it is meant for."""

    model_config = ConfigDict(extra="forbid")

    asks_what_is_wrong: bool
    understands_reason: bool
    answers_reason: bool
    understands_worry: bool
    answers_worry: bool
    presses: bool


class Belief:
    """The state of mind of one person in one conversation."""

    def __init__(self, *, openness: int, patience: int, has_worry: bool = True) -> None:
        self.has_agreed = False
        self._needed = _NEEDED[openness] if has_worry else math.ceil(_NEEDED[openness] / 2)
        self._waits = _WAITS[patience]
        self._reason = 0
        self._worry = 0
        self._pressure = 0
        self._nothing_new = 0
        # Without a worry there is nothing to open up about.
        self._is_open = not has_worry
        self._moves: list[Move] = []
        self._has_offered = False

    def take(self, reading: Reading | None, *, is_last_chance: bool = False) -> Move:
        """Takes in what was said and decides what to do. Someone who agreed needs no reading."""
        if self.has_agreed or reading is None:
            return "keep_to_it"
        self._weigh(reading)
        move = self._decide(reading, is_last_chance=is_last_chance)
        self.has_agreed = move == "agree"
        self._is_open = self._is_open or move == "open_up"
        self._moves.append(move)
        self._has_offered = self._has_offered or move == "offer_a_part"
        return move

    @property
    def is_repeating(self) -> bool:
        """Whether the last move is one they already made earlier."""
        return self._moves[-1:] != [] and self._moves[-1] in self._moves[:-1]

    @property
    def is_worry_what_is_left(self) -> bool:
        return self._reason >= self._worry

    @property
    def _points(self) -> int:
        return self._reason + self._worry - self._pressure

    def _weigh(self, reading: Reading) -> None:
        before = self._reason, self._worry, self._pressure
        pressed = reading.presses
        reason = _after(
            self._reason, reading.understands_reason, reading.answers_reason, pressed=pressed
        )
        worry = _after(
            self._worry, reading.understands_worry, reading.answers_worry, pressed=pressed
        )
        # The reason comes first: it is what they said out loud.
        for_reason = min(_MOST_AT_ONCE, reason - self._reason)
        self._reason += for_reason
        self._worry += min(_MOST_AT_ONCE - for_reason, worry - self._worry)
        listens = (
            reading.asks_what_is_wrong or reading.understands_reason or reading.understands_worry
        )
        if pressed:
            self._pressure = min(_MOST_PRESSURE, self._pressure + 1)
        elif listens:
            self._pressure = max(0, self._pressure - 1)
        has_gained = self._reason + self._worry > before[0] + before[1]
        has_calmed = self._pressure < before[2]
        opens_up = reading.asks_what_is_wrong and not self._is_open
        self._nothing_new = 0 if has_gained or has_calmed or opens_up else self._nothing_new + 1

    def _decide(self, reading: Reading, *, is_last_chance: bool) -> Move:
        if self._points >= self._needed:
            return "agree"
        if is_last_chance or self._nothing_new >= self._waits:
            is_close = self._points >= self._needed - 1
            return "offer_a_part" if is_close and not self._has_offered else "leave"
        if self._is_open:
            return "still_against"
        # Unasked, people first want their reason answered more than once.
        if reading.asks_what_is_wrong or self._reason >= _MOST:
            return "open_up"
        return "object"


def _after(points: int, is_understood: bool, is_answered: bool, *, pressed: bool) -> int:
    """The points a message is worth. Another answer adds to the first, saying it again does not."""
    heard = _UNDERSTOOD * is_understood + _ANSWERED * is_answered
    more = points + 1 if points and is_answered and not pressed else points
    return min(_MOST, max(points, heard, more))
