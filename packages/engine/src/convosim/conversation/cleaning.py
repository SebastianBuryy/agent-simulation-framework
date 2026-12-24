"""Normalisation of raw model output into a single speaker's reply."""

import re
from collections.abc import Sequence
from dataclasses import dataclass

# Spelled out, because small models sign off every message with a terse marker such as "[END]".
END_MARKER = "[CONVERSATION OVER]"
_QUOTE_PAIRS = frozenset({'""', "''", "\u201c\u201d", "\u2018\u2019"})
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.IGNORECASE | re.DOTALL)
_UNTERMINATED_THINK = re.compile(r"\A\s*<think>.*", re.IGNORECASE | re.DOTALL)
_UNOPENED_THINK = re.compile(r"\A.*</think>", re.IGNORECASE | re.DOTALL)
_EXCESS_NEWLINES = re.compile(r"\n{3,}")


@dataclass(frozen=True)
class CleanReply:
    """A cleaned reply and whether it signalled the end of the conversation."""

    text: str
    ended: bool


def clean_reply(
    raw: str,
    *,
    speaker: str,
    participants: Sequence[str],
    end_marker: str = END_MARKER,
) -> CleanReply:
    """Returns the reply with role-play artefacts removed.

    Removes reasoning blocks, surrounding quotes and the speaker's own label, drops anything from
    the first line that begins another participant's label (a model writing
    the other side of the dialogue), and detects the end marker.
    """
    text = _strip_quotes(strip_reasoning(raw).strip()).strip()
    text = _label(speaker, anchor=r"\A").sub("", text, count=1).lstrip()

    others = [name for name in participants if name != speaker]
    if others:
        cut = _label("|".join(re.escape(n) for n in others), anchor=r"^", escaped=True).search(text)
        if cut:
            text = text[: cut.start()]

    ended = end_marker in text
    if ended:
        text = text.split(end_marker, 1)[0]

    return CleanReply(text=_EXCESS_NEWLINES.sub("\n\n", text.strip()), ended=ended)


def strip_reasoning(text: str) -> str:
    """Removes `<think>` blocks, including one that never ends or lost its opening tag."""
    text = _UNTERMINATED_THINK.sub("", _THINK_BLOCK.sub("", text))
    return _UNOPENED_THINK.sub("", text)


def _strip_quotes(text: str) -> str:
    """Removes one pair of matching quotes that wraps the whole text."""
    if len(text) >= 2 and text[0] + text[-1] in _QUOTE_PAIRS:
        return text[1:-1]
    return text


def _label(name: str, *, anchor: str, escaped: bool = False) -> re.Pattern[str]:
    """Compiles a pattern for `Name:`, `**Name**:` or `**Name:**` at `anchor`."""
    body = name if escaped else re.escape(name)
    pattern = rf"{anchor}[ \t]*(?:\*\*)?(?:{body})(?:\*\*[ \t]*:|[ \t]*:(?:\*\*)?)"
    return re.compile(pattern, re.IGNORECASE | re.MULTILINE)
