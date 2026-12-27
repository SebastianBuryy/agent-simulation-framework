"""Asks the model how a message lands, and tells it what the next one has to do."""

from collections.abc import Sequence

from convosim.conversation.belief import Belief, Move
from convosim.models.run import Turn
from convosim.models.scenario import Persona
from convosim.providers.base import ChatMessage

_CONTEXT_TURNS = 4
_READ = (
    "You read one moment of a conversation and answer yes or no questions about it. You take no "
    "side.\n"
    "{name} is against something that the others want.\n"
    "- The reason {name} gives: {reason}\n"
    "- What really worries {name}: {worry}\n"
    "Judge only the new message, in the light of what came before. Return JSON, true or false for "
    "each:\n"
    "- asks_what_is_wrong: it asks {name} what is holding them back, what they need or what "
    "worries them.\n"
    "- understands_reason: it shows that the speaker has taken in the reason {name} gives.\n"
    "- answers_reason: it has a fact, a step, an offer or a way to do it that makes that reason "
    "weigh less. It need not solve everything.\n"
    "- understands_worry: it shows that the speaker has taken in what really worries {name}, or "
    "something close to it.\n"
    "- answers_worry: it has a fact, a step, an offer or a promise that makes that worry smaller. "
    "It need not solve everything.\n"
    "- presses: it demands a yes, insists that the speaker is right, or waves away or belittles "
    "what {name} said, whatever else it says. Asking plainly for something is not pressing."
)
_NOT_YET = (
    "Your answer in this message is not yes: agree to nothing, promise nothing, offer nothing."
)
_SAY: dict[Move, str] = {
    "object": _NOT_YET + " Answer what was just said, and give your reason: {reason} Let it show "
    "that there is more behind it, without saying what.",
    "open_up": _NOT_YET + " Say plainly what really worries you: {worry}",
    "still_against": _NOT_YET + " Answer what was just said, and say what it does not solve for "
    "you yet. What bothers you most now: {left} You have told them, so do not say it again in the "
    "same words.",
    "offer_a_part": "You will not agree to all of it, but you have been moved a little. In this "
    "message offer one clearly smaller part that you can agree to, in plain words.",
    "agree": "You have come round. In this message you agree for yourself, to all of it and in "
    "plain words. If it is news and there is nothing to agree to, you accept it and turn to what "
    "comes next. Let them notice what changed your mind, the way you would say it to them.",
    "keep_to_it": "You have already agreed. Stand by it, settle what is left and bring the talk to "
    "a friendly close. Raise no new objection.",
    "leave": "Nothing new is coming and your answer is no. In this message say so in plain words, "
    "let them know why, and say goodbye.",
}
# From the second time on. Told the same thing each time, people said the same thing each time.
_SAY_AGAIN: dict[Move, str] = {
    "object": _NOT_YET + " They know your reason, so do not say it again: {reason} Answer what was "
    "just said and say why it does not settle that for you. Let it show that there is more behind "
    "it, without saying what.",
    "leave": "You have said no and goodbye, and it stays that way. Say so in one short sentence.",
}


def reading_messages(persona: Persona, transcript: Sequence[Turn]) -> list[ChatMessage]:
    """Asks what the messages since `persona` last spoke do for them."""
    last = max((i for i, turn in enumerate(transcript) if turn.speaker == persona.name), default=-1)
    before = transcript[max(0, last + 1 - _CONTEXT_TURNS) : last + 1]
    earlier = _lines(before) or "(nothing)"
    question = f"Before:\n{earlier}\n\nNew message:\n{_lines(transcript[last + 1 :])}"
    system = _READ.format(
        name=persona.name, reason=persona.reason, worry=persona.worry or "nothing else"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": question}]


def with_decision(
    messages: Sequence[ChatMessage], persona: Persona, belief: Belief, move: Move
) -> list[ChatMessage]:
    """Adds what was decided at the very end. Further up, models agreed in spite of it."""
    left = persona.worry if persona.worry and belief.is_worry_what_is_left else persona.reason
    template = _SAY_AGAIN.get(move, _SAY[move]) if belief.is_repeating else _SAY[move]
    say = template.format(reason=persona.reason, worry=persona.worry, left=left)
    *others, last = messages
    return [
        *others,
        {"role": last["role"], "content": f"{last['content']}\n\nFor this message: {say}"},
    ]


def _lines(turns: Sequence[Turn]) -> str:
    return "\n".join(f"{turn.speaker}: {turn.text}" for turn in turns)
