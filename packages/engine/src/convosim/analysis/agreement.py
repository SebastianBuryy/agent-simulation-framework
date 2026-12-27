"""Decides whether the two sides agreed, from what the judge cites in the transcript.

Judges tend to report an open offer as a deal, so they have to show where the agreement
is and the rules here check it.
"""

import re
from collections.abc import Sequence
from typing import Any, Literal, get_args

from pydantic import BaseModel

from convosim.conversation.prompts import SYSTEM_SPEAKER
from convosim.models import Agreement, OutcomeSpec, OutcomeValue, Scenario, Turn

type Evidence = Literal["final_proposal", "last_answer"]
ReplyKind = Literal["accepted", "conditional", "countered", "declined", "undecided", "no_reply"]

_NON_WORD = re.compile(r"[\W_]+")


class FinalProposal(BaseModel):
    """The last concrete proposal in a conversation and how the other side answered it."""

    terms: str
    proposal_turn: int
    reply_turn: int | None
    reply_quote: str | None
    reply: ReplyKind


class LastAnswer(BaseModel):
    """The other side's last answer to what the protagonist wanted, in its own words."""

    turn: int
    quote: str


_PROPOSAL_SCHEMA: dict[str, Any] = {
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


_ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"turn": {"type": "integer"}, "quote": {"type": "string"}},
    "required": ["turn", "quote"],
    "additionalProperties": False,
}
EVIDENCE_SCHEMAS: dict[Evidence, dict[str, Any]] = {
    "final_proposal": _PROPOSAL_SCHEMA,
    "last_answer": _ANSWER_SCHEMA,
}


def evidence_needed(scenario: Scenario) -> Evidence | None:
    """What the judge must cite before an outcome of `scenario` can rest on an agreement.

    Figures are offered, countered and accepted, so there the judge describes the final
    proposal and code decides. Judges get a plain yes or no right by themselves. There it
    is enough to cite the answer.
    """
    agreed = [outcome for outcome in scenario.outcomes if outcome.without_agreement]
    if not agreed:
        return None
    return "final_proposal" if any(o.type == "number" for o in agreed) else "last_answer"


def find_agreement(
    proposal: FinalProposal | None, scenario: Scenario, turns: Sequence[Turn]
) -> Agreement | None:
    """Returns the agreement `proposal` led to, or None if the other side did not accept it.

    Raises `ValueError`, phrased for the judge, when the acceptance is not cited, its words
    are misquoted or it comes from the side that made the proposal.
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
        # Several people can share a side, and one of them often approves what another backed.
        raise ValueError(
            f"final_proposal: #{offer.index} and #{answer.index} come from the same side. One "
            f"must be from {protagonist} and the other from somebody else. If #{answer.index} "
            f"approves what {protagonist} asked for, make proposal_turn the message in which "
            f"{protagonist} asked for it. If {protagonist} never answered the offer, the reply "
            "is no_reply"
        )
    if not is_quoted(proposal.reply_quote or "", answer.text):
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


def confirm_answer(
    answer: LastAnswer | None,
    scenario: Scenario,
    turns: Sequence[Turn],
    values: dict[str, OutcomeValue],
) -> Agreement | None:
    """Returns the agreement that `values` claim, once the judge has shown where it is.

    Raises `ValueError`, phrased for the judge, when the cited words are not the other side's.
    """
    if not _claim_agreement(scenario.outcomes, values):
        return None
    protagonist = scenario.protagonist.name
    said = {t.index: t.text for t in turns if t.speaker not in (SYSTEM_SPEAKER, protagonist)}
    if answer is None or answer.turn not in said:
        raise ValueError(f"last_answer: cite a message by someone other than {protagonist}")
    if not is_quoted(answer.quote, said[answer.turn]):
        raise ValueError(
            f"last_answer: the quote does not appear in #{answer.turn}. Copy the words exactly"
        )
    return Agreement(acceptance_turn=answer.turn, acceptance_quote=answer.quote)


def _claim_agreement(outcomes: Sequence[OutcomeSpec], values: dict[str, OutcomeValue]) -> bool:
    """Whether any value needs an agreement. True or false questions decide if there are any."""
    agreed = [outcome for outcome in outcomes if outcome.without_agreement]
    deciding = [outcome for outcome in agreed if outcome.type == "boolean"] or agreed
    return any(
        (value := values[outcome.name]) is not None
        and value not in (outcome.without_agreement or [])
        for outcome in deciding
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


def is_quoted(quote: str, text: str) -> bool:
    words = _words(quote)
    return bool(words) and f" {words} " in f" {_words(text)} "


def _words(text: str) -> str:
    """Reduces text to lowercase words, so punctuation and spacing cannot break a match."""
    return _NON_WORD.sub(" ", text.casefold()).strip()
