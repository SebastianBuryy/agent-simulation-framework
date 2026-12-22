"""Decides whether the two sides agreed, from what the judge cites in the transcript.

Judges tend to report an open offer as a deal. So the judge only describes the final
proposal and the reply to it, and the rules here decide whether that is an agreement.
"""

import re
from collections.abc import Sequence
from typing import Any, Literal, get_args

from pydantic import BaseModel

from convosim.conversation.prompts import SYSTEM_SPEAKER
from convosim.models import Agreement, OutcomeSpec, OutcomeValue, Scenario, Turn

ReplyKind = Literal["accepted", "conditional", "countered", "declined", "undecided", "no_reply"]

_NON_WORD = re.compile(r"[\W_]+")


class FinalProposal(BaseModel):
    """The last concrete proposal in a conversation and how the other side answered it."""

    terms: str
    proposal_turn: int
    reply_turn: int | None
    reply_quote: str | None
    reply: ReplyKind


PROPOSAL_SCHEMA: dict[str, Any] = {
    "type": ["object", "null"],
    "properties": {
        "terms": {"type": "string"},
        "proposal_turn": {"type": "integer"},
        "reply_turn": {"type": ["integer", "null"]},
        "reply_quote": {"type": ["string", "null"]},
        "reply": {"type": "string", "enum": list(get_args(ReplyKind))},
    },
    "required": ["terms", "proposal_turn", "reply_turn", "reply_quote", "reply"],
    "additionalProperties": False,
}


def needs_agreement(scenario: Scenario) -> bool:
    """Whether any outcome of `scenario` depends on the two sides agreeing."""
    return any(outcome.without_agreement for outcome in scenario.outcomes)


def find_agreement(
    proposal: FinalProposal | None, scenario: Scenario, turns: Sequence[Turn]
) -> Agreement | None:
    """Returns the agreement `proposal` led to, or None if the other side did not accept it.

    Raises `ValueError`, phrased for the judge, when the acceptance is
    not cited or its words are misquoted.
    """
    if proposal is None or proposal.reply != "accepted":
        return None
    if proposal.reply_turn is None:
        raise ValueError(
            "final_proposal: the reply is accepted but reply_turn is null. If "
            f"#{proposal.proposal_turn} is itself the message that approves something, make it "
            "the reply_turn, quote its approving words, and make proposal_turn the earlier "
            "message that asked for it. If nobody said yes, the reply is no_reply"
        )
    spoken = {turn.index: turn for turn in turns if turn.speaker != SYSTEM_SPEAKER}
    offer, answer = spoken.get(proposal.proposal_turn), spoken.get(proposal.reply_turn)
    if offer is None or answer is None or answer.index <= offer.index:
        return None
    protagonist = scenario.protagonist.name
    if (offer.speaker == protagonist) == (answer.speaker == protagonist):
        return None
    quote = _words(proposal.reply_quote or "")
    if not quote or f" {quote} " not in f" {_words(answer.text)} ":
        raise ValueError(
            f"final_proposal: the reply_quote does not appear in #{answer.index}. "
            "Copy the accepting words exactly, or choose another reply if there are none"
        )
    return Agreement(
        terms=proposal.terms,
        proposal_turn=offer.index,
        acceptance_turn=answer.index,
        acceptance_quote=proposal.reply_quote or "",
    )


def without_agreement(
    outcomes: Sequence[OutcomeSpec], values: dict[str, OutcomeValue]
) -> dict[str, OutcomeValue]:
    """Replaces values that only an agreement could justify with each outcome's fallback."""
    allowed = {outcome.name: outcome.without_agreement for outcome in outcomes}
    return {
        name: options[0]
        if (options := allowed[name]) and value is not None and value not in options
        else value
        for name, value in values.items()
    }


def _words(text: str) -> str:
    """Reduces text to lowercase words, so punctuation and spacing cannot break a match."""
    return _NON_WORD.sub(" ", text.casefold()).strip()
