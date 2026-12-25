"""What the judge is told about a finished conversation."""

from collections.abc import Sequence

from convosim.analysis.agreement import evidence_needed
from convosim.analysis.statements import speakers_needed
from convosim.conversation.prompts import transcript_line
from convosim.models import OutcomeSpec, Scenario, Turn
from convosim.providers.base import ChatMessage

_JUDGE_INSTRUCTIONS = (
    "You are an impartial analyst. Read the conversation below and report what "
    "actually happened. Base every answer only on what the participants said. "
    "Do not guess about anything the conversation does not settle."
)

_PROPOSAL_INSTRUCTIONS = (
    "Start with final_proposal: the last concrete proposal either side made, and how the other "
    "side answered it. The two sides are {protagonist} and everyone else. Give the proposal's "
    "terms and its #, then the # of the other side's reply and its key words, copied exactly. "
    "Classify the reply as one of:\n"
    "- accepted: clearly says yes to the terms as proposed. This includes approving or "
    "confirming what the other side asked for, or something better for them. The terms are then "
    "the figures that were approved.\n"
    "- conditional: says yes only if something changes, or is merely open to it.\n"
    "- countered: answers with different terms.\n"
    "- declined: says no.\n"
    "- undecided: wants to think, check or follow up later.\n"
    "- no_reply: the conversation stopped before the other side answered. The reply # and "
    "words are then null.\n"
    "Thanks, praise and confirmations after an acceptance are not new proposals, so look past "
    "them to the proposal that was accepted. "
    "Work back from the end of the conversation. When a proposal was countered and the counter "
    "was then accepted, the final proposal is the counter. "
    "Use null for final_proposal if nobody made a concrete proposal. The two sides have an "
    "agreement only if the reply is accepted."
)

_ANSWER_INSTRUCTIONS = (
    "Start with last_answer: the last message in which someone other than {protagonist} answers "
    "what {protagonist} wants, whether that is a yes, a no or something in between. Give its # "
    "and its key words, copied exactly.\n"
    "They have agreed if they said yes, or if {protagonist} accepted what they offered. A yes "
    "commits them to the thing itself, even if it is grudging. If they only said that they will "
    "consider it, look into it, might do it, or want to hear more or see options first, they have "
    "not agreed, however friendly it sounds."
)
_EVIDENCE_INSTRUCTIONS = {
    "final_proposal": _PROPOSAL_INSTRUCTIONS,
    "last_answer": _ANSWER_INSTRUCTIONS,
}

_STATEMENT_INSTRUCTIONS = (
    "Fill in statements for these outcomes. Each is true only if every person listed for it said "
    "so themselves:\n{needed}\n"
    "For each person give the # and the key words, copied exactly, of the last message in which "
    "they themselves speak to it. Use only messages that start with that person's name. "
    "shows_it is true if those words are enough by the outcome's own description, given below. "
    "Where it asks for a yes, a yes that also says how it should be done is still a yes, but "
    "wanting to consider it or see something first is not. Nobody can speak for someone else, "
    "and silence is not enough."
)

_FINDINGS_INSTRUCTIONS = (
    "For turning_point, give the # of the message that decided how this conversation ended, and "
    "one sentence on why it did. For objections, list the reasons the others gave for resisting "
    "what {protagonist} wanted, at most three, most important first. Write each as a short "
    "phrase in general terms, without names or # numbers, for example 'The timing is wrong'. "
    "Leave out {protagonist}'s own requests and complaints. Use an empty list if nobody resisted."
)


_FIGURE_INSTRUCTIONS = (
    "Do not calculate anything. Copy the agreed figure as it was said, and give its kind: "
    "new_total for the full amount after the change, increase for the amount added, or percent "
    "for a percentage. If both an amount and a percentage were agreed, copy the amount."
)


def build_judge_messages(scenario: Scenario, transcript: Sequence[Turn]) -> list[ChatMessage]:
    """Builds the messages that ask the judge to extract the scenario's outcomes."""
    outcomes = "\n".join(_describe_outcome(outcome) for outcome in scenario.outcomes)
    sections = [_JUDGE_INSTRUCTIONS, f"Situation: {scenario.situation}"]
    if evidence := evidence_needed(scenario):
        instructions = _EVIDENCE_INSTRUCTIONS[evidence]
        sections.append(instructions.format(protagonist=scenario.protagonist.name))
    if people := speakers_needed(scenario):
        needed = "\n".join(f"- {outcome}: {', '.join(names)}" for outcome, names in people.items())
        sections.append(_STATEMENT_INSTRUCTIONS.format(needed=needed))
    sections.append(f"Outcomes to report:\n{outcomes}")
    sections.append(_FINDINGS_INSTRUCTIONS.format(protagonist=scenario.protagonist.name))
    lines = "\n".join(_judge_line(turn) for turn in transcript) or "(No one spoke.)"
    return [
        {"role": "system", "content": "\n\n".join(sections)},
        {"role": "user", "content": f"Conversation:\n{lines}"},
    ]


def _judge_line(turn: Turn) -> str:
    return f"#{turn.index} {transcript_line(turn)}"


def _describe_outcome(outcome: OutcomeSpec) -> str:
    line = f"- {outcome.name} ({outcome.type}): {outcome.description}"
    if outcome.categories:
        line += f" Choose one of: {', '.join(outcome.categories)}."
    if outcome.percent_above is not None:
        line += f" {_FIGURE_INSTRUCTIONS}"
    return line
