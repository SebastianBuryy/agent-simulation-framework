"""All prompt text sent to models, kept in one place."""

from collections.abc import Sequence

from convosim.conversation.cleaning import END_MARKER
from convosim.models.run import Turn
from convosim.models.scenario import OutcomeSpec, Persona, Scenario, Strategy
from convosim.providers.base import ChatMessage

SYSTEM_SPEAKER = "system"

_RULES = (
    "Stay in character. Reply with only your next spoken message, 1\u20134 sentences.",
    "Do not write lines for anyone else.",
    "Do not make up facts, figures, offers or achievements. If you are asked for something you "
    "were not told, say you do not have it to hand.",
    "Once you have what you need to decide, take a clear position instead of asking again. "
    "Never repeat a message.",
    "Most messages need no marker. Only when the whole conversation is finished, because an offer "
    f"was clearly accepted or refused and goodbyes are said, add {END_MARKER} after your goodbye.",
)
_WRAP_UP_TURNS = 3
_WRAP_UP = (
    "Time is nearly up. Settle it now: accept what is on the table, refuse it, or make your "
    "final offer, in plain words."
)
_LAST_MESSAGE = (
    "This is the last message of the conversation, so nobody can answer it. Do not ask a "
    "question or make a new offer. Say plainly whether you accept or refuse the latest offer, or "
    "that there is no deal today."
)
_NOT_STARTED = "(The conversation is about to begin.)"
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


def join_note(persona: Persona) -> str:
    """The system note announcing that a persona has entered the conversation."""
    return f"{persona.name} ({persona.role}) joins the conversation."


def build_participant_messages(
    scenario: Scenario,
    persona: Persona,
    *,
    strategy: Strategy | None,
    mood: str | None,
    character: str = "",
    transcript: Sequence[Turn],
    turns_left: int | None = None,
) -> list[ChatMessage]:
    """Builds the system and user messages that ask `persona` for its next turn.

    `turns_left` counts this turn. Near zero, the persona is told to bring things to a close.
    """
    system = _system_prompt(scenario, persona, strategy, mood, character, transcript)
    if turns_left is not None and turns_left <= _WRAP_UP_TURNS:
        system = f"{system}\n\n{_LAST_MESSAGE if turns_left == 1 else _WRAP_UP}"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": _user_prompt(persona, transcript)},
    ]


def build_judge_messages(scenario: Scenario, transcript: Sequence[Turn]) -> list[ChatMessage]:
    """Builds the messages that ask the judge to extract the scenario's outcomes."""
    outcomes = "\n".join(_describe_outcome(outcome) for outcome in scenario.outcomes)
    sections = [_JUDGE_INSTRUCTIONS, f"Situation: {scenario.situation}"]
    if any(outcome.without_agreement for outcome in scenario.outcomes):
        sections.append(_PROPOSAL_INSTRUCTIONS.format(protagonist=scenario.protagonist.name))
    sections.append(f"Outcomes to report:\n{outcomes}")
    sections.append(_FINDINGS_INSTRUCTIONS.format(protagonist=scenario.protagonist.name))
    lines = "\n".join(_judge_line(turn) for turn in transcript) or "(No one spoke.)"
    return [
        {"role": "system", "content": "\n\n".join(sections)},
        {"role": "user", "content": f"Conversation:\n{lines}"},
    ]


def _system_prompt(
    scenario: Scenario,
    persona: Persona,
    strategy: Strategy | None,
    mood: str | None,
    character: str,
    transcript: Sequence[Turn],
) -> str:
    sections = [
        scenario.situation,
        f"You are {persona.name}, {persona.role}.",
        f"About you: {persona.public_profile}",
        f"Private, known only to you: {persona.private_brief}",
    ]
    if mood:
        sections.append(f"Today: {mood}")
    if character:
        sections.append(f"Your character: {character}")
    others = _present_others(scenario, persona, transcript)
    if others:
        sections.append(
            "Others in the conversation:\n" + "\n".join(_describe_other(p) for p in others)
        )
    if strategy:
        sections.append(f"Your approach: {strategy.instructions}")
    sections.append("\n".join(_RULES))
    return "\n\n".join(sections)


def _present_others(
    scenario: Scenario, persona: Persona, transcript: Sequence[Turn]
) -> list[Persona]:
    announced = {turn.text for turn in transcript if turn.speaker == SYSTEM_SPEAKER}
    return [
        other
        for other in scenario.participants()
        if other.name != persona.name
        and (other.joins_at_turn == 0 or join_note(other) in announced)
    ]


def _describe_other(persona: Persona) -> str:
    return f"- {persona.name}, {persona.role}. {persona.public_profile}"


def _user_prompt(persona: Persona, transcript: Sequence[Turn]) -> str:
    if transcript:
        body = "Conversation so far:\n" + "\n".join(_transcript_line(turn) for turn in transcript)
    else:
        body = _NOT_STARTED
    return f"{body}\n\nWrite {persona.name}'s next message."


def _transcript_line(turn: Turn) -> str:
    if turn.speaker == SYSTEM_SPEAKER:
        return f"[{turn.text}]"
    return f"{turn.speaker}: {turn.text}"


def _judge_line(turn: Turn) -> str:
    return f"#{turn.index} {_transcript_line(turn)}"


def _describe_outcome(outcome: OutcomeSpec) -> str:
    line = f"- {outcome.name} ({outcome.type}): {outcome.description}"
    if outcome.categories:
        line += f" Choose one of: {', '.join(outcome.categories)}."
    if outcome.percent_above is not None:
        line += f" {_FIGURE_INSTRUCTIONS}"
    return line
