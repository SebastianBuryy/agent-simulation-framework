"""Rule-based choice of who speaks next."""

import re
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass
class SpeakerState:
    """Mutable rotation counter shared across the turns of one conversation."""

    rotation: int = 0


def next_speaker(
    state: SpeakerState,
    *,
    protagonist: str,
    active_counterparts: Sequence[str],
    last_speaker: str | None,
    last_text: str,
) -> str:
    """Returns the name of the participant who speaks next.

    Rules, in order: the protagonist opens; a counterpart addressed by name in
    the last message replies (the earliest mention wins); after the protagonist,
    counterparts take turns in rotation; otherwise the protagonist replies.
    Rotating advances `state.rotation`. Only counterparts can be addressed.
    """
    if last_speaker is None:
        return protagonist

    addressed = _earliest_addressed(active_counterparts, last_speaker, last_text)
    if addressed is not None:
        return addressed

    if last_speaker == protagonist and active_counterparts:
        speaker = active_counterparts[state.rotation % len(active_counterparts)]
        state.rotation += 1
        return speaker
    return protagonist


def _earliest_addressed(counterparts: Sequence[str], last_speaker: str, text: str) -> str | None:
    earliest: tuple[int, str] | None = None
    for name in counterparts:
        if name == last_speaker:
            continue
        # "I will check" does not address someone called Will.
        flags = re.IGNORECASE if name.islower() else 0
        match = re.search(rf"\b{re.escape(name)}\b", text, flags)
        if match and (earliest is None or match.start() < earliest[0]):
            earliest = (match.start(), name)
    return earliest[1] if earliest else None
