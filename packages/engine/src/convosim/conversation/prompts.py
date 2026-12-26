"""What the people in a conversation are told. The judge has its own `judge_prompts`."""

from collections.abc import Sequence

from convosim.conversation.cleaning import END_MARKER
from convosim.models.run import Turn
from convosim.models.scenario import Persona, Scenario, Strategy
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
_LEAST = (
    "The least you would accept: {statement} Ask for what you really want first, and argue for "
    "it. If they plainly will not go that far, take this or anything better rather than leave "
    "with nothing. Never say that it is your minimum."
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
_APPROACH = (
    "Your approach: {} Follow it in what you do and in how you sound, even where you would "
    "rather be gentler or firmer. Do not repeat a step you have already taken: go on to the next."
)
_AGREED = (
    "They have agreed, so your approach is done and there is nothing left to plan. Answer what "
    "they still ask, thank them and say goodbye."
)
_NOT_STARTED = "(The conversation is about to begin.)"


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
    is_agreed: bool = False,
) -> list[ChatMessage]:
    """Builds the system and user messages that ask `persona` for its next turn.

    `turns_left` counts this turn. Near zero, the persona is told to bring things to a close.
    `is_agreed` says that everyone who had something against it has come round.
    """
    system = _system_prompt(scenario, persona, mood, character, transcript)
    if turns_left is not None and turns_left <= _WRAP_UP_TURNS:
        system = f"{system}\n\n{_LAST_MESSAGE if turns_left == 1 else _WRAP_UP}"
    # At the very end, because some models played every approach alike when it came earlier.
    closing = ""
    if strategy:
        closing = _AGREED if is_agreed else _APPROACH.format(strategy.instructions)
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": _user_prompt(persona, transcript, closing)},
    ]


def _system_prompt(
    scenario: Scenario,
    persona: Persona,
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
    if persona.reason.strip():
        sections.append(f"Why you are against it at first: {persona.reason}")
        if persona.worry.strip():
            sections.append(
                f"What is really behind it: {persona.worry} Keep it to yourself until you are told "
                "to say it."
            )
    if mood:
        sections.append(f"Today: {mood}")
    if character:
        sections.append(f"Your character: {character}")
    others = _present_others(scenario, persona, transcript)
    if others:
        sections.append(
            "Others in the conversation:\n" + "\n".join(_describe_other(p) for p in others)
        )
    if scenario.compromise and persona.name == scenario.protagonist.name:
        statement = scenario.compromise.statement.rstrip(" .")
        sections.append(_LEAST.format(statement=f"{statement}."))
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


def _user_prompt(persona: Persona, transcript: Sequence[Turn], closing: str) -> str:
    if transcript:
        body = "Conversation so far:\n" + "\n".join(transcript_line(turn) for turn in transcript)
    else:
        body = _NOT_STARTED
    request = f"{body}\n\nWrite {persona.name}'s next message."
    return f"{request}\n\n{closing}" if closing else request


def transcript_line(turn: Turn) -> str:
    if turn.speaker == SYSTEM_SPEAKER:
        return f"[{turn.text}]"
    return f"{turn.speaker}: {turn.text}"
