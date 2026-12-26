"""What the model is asked when it looks for the parts of a game plan."""

from convosim.analysis.exchanges import Check

CONCERN_INSTRUCTIONS = (
    "Below are numbered exchanges from conversations that ended well for {me}. The "
    'others often had this concern: "{concern}". Pick the exchange in which they raise that '
    "concern and {me} answers it best. A good answer gives a fact, an offer or a way out. "
    "An answer that only repeats the request is a poor one."
)
REQUEST_INSTRUCTIONS = (
    "Below are numbered exchanges from conversations in which {me} got what they wanted: "
    "{goal}\n"
    "Pick the exchange in which {me} asks for it most plainly and gets the clearest yes."
)
COMPROMISE_INSTRUCTIONS = (
    "Below are numbered exchanges from conversations in which {me} did not get everything, but "
    "settled for something smaller: {least}\n"
    "Pick the exchange in which {me} asks for that or takes it up most plainly and gets the "
    "clearest yes."
)
NEWS_INSTRUCTIONS = (
    "Below are numbered exchanges from conversations in which {me} had to tell someone bad news. "
    "They went well by this measure: {goal}\n"
    "Pick the exchange in which {me} gives the news itself most plainly and kindly, without "
    "leaving any hope that it can change."
)
_RAISED = (
    'People had this concern: "{concern}". Read one message by {{person}}. raised: in this message '
    "{{person}} voices that concern, in whatever words. something_else: {{person}} talks about "
    "something else, has accepted it, or asks what happens next."
)
GAVE_GROUND = Check(
    question="{person} objected and got an answer. Did the answer help? Judge only by {person}'s "
    "last message. agrees: accepts or offers something. gives_ground: is clearly more willing "
    "than before. no_change: still asks, doubts or repeats the objection. pushes_back: is angrier "
    "or refuses.",
    verdicts=("agrees", "gives_ground", "no_change", "pushes_back"),
    good=("agrees", "gives_ground"),
)
SETTLED = Check(
    question="{person} was given bad news that cannot be changed, and reacted. Then they got an "
    "answer. Did the answer help {person}? Judge only by {person}'s last message. accepts: shows "
    "they understand that it is final. settles: is calmer than before, or turns to practical "
    "questions such as what happens next. no_change: still asks why, doubts it or tries to change "
    "it. pushes_back: is angrier, hurt or accusing.",
    verdicts=("accepts", "settles", "no_change", "pushes_back"),
    good=("accepts", "settles"),
)
CALM = Check(
    question="Read one message by {person}. What is its tone? calm: polite or matter-of-fact. "
    "shocked: cannot believe it. angry: annoyed, sarcastic or accusing.",
    verdicts=("calm", "shocked", "angry"),
    good=("calm",),
    reads="last",
)
_NOT_YET_OFFERED = (
    "This is what {me} wants: {goal}\nRead one message by {{person}}. offered: in this message "
    "{{person}} already offers or accepts that. not_yet: {{person}} asks, doubts, objects or sets "
    "a condition."
)


def raised(concern: str) -> Check:
    """Rules out replies to a message that is about something else."""
    return Check(
        question=_RAISED.format(concern=_without_braces(concern)),
        verdicts=("raised", "something_else"),
        good=("raised",),
        reads="first",
    )


def not_yet_offered(me: str, goal: str) -> Check:
    """Rules out replies to someone who had already come round."""
    return Check(
        question=_NOT_YET_OFFERED.format(me=me, goal=_without_braces(goal)),
        verdicts=("offered", "not_yet"),
        good=("not_yet",),
        reads="first",
    )


def _without_braces(text: str) -> str:
    """Braces would be taken for a field when the question is filled in."""
    return text.replace("{", "(").replace("}", ")")
