"""Asks the user for what a draft would otherwise have to make up.

The code decides what is worth asking. The model only finds the words that already tell it, and
words the question so that it is about this conversation.
"""

from typing import NamedTuple

from pydantic import BaseModel, ConfigDict, Field

from convosim.analysis.agreement import is_quoted
from convosim.builder.account import Account
from convosim.builder.asking import ask
from convosim.models import Usage
from convosim.providers.base import Provider


class _Need(NamedTuple):
    what: str
    ask: str


# The most useful first. The names are the fields of `_Missing`.
_NEEDS = {
    "reason": _Need(
        "why the other person is against this, in what they have said or are likely to say. What "
        "they do or have done is not a reason",
        "what they have said about it so far, or what the writer expects them to say first",
    ),
    "case": _Need(
        "facts that speak for the writer. What the writer wants is not such a fact",
        "what else the writer has done, knows or can offer that would help, beyond what the "
        "account says",
    ),
    "person": _Need(
        "what the other person is like, such as how they react when something is asked of them. "
        "Their name or job does not tell this",
        "how they usually react when the writer asks them for something",
    ),
    "worry": _Need(
        "what the other person worries about but would not say at once",
        "what the writer thinks might worry them about it",
    ),
    "least": _Need(
        "the least the writer would still be content with if they do not get everything",
        "what the writer would still be happy with if the answer is no",
    ),
}
# There is always more to say for yourself, and models take any detail for enough of it.
_ALWAYS_ASKED = "case"

_INSTRUCTIONS = (
    "Someone is about to have a difficult conversation and wants to rehearse it with simulated "
    "people. They wrote the account below. Find out what is still missing.\n"
    "For each field give\n"
    "- words: the words of the account that already tell this, copied exactly. null if the "
    "account does not tell it.\n"
    "- question: one short question to the writer. Say 'you' to the writer, and name the people "
    "and things of their account. Use everyday words, as a friend would, and ask about one thing. "
    "Never suggest an answer.\n"
    "The fields:\n"
    + "\n".join(f"- {name}: {need.what}. Ask {need.ask}." for name, need in _NEEDS.items())
    + "\nWrite the questions in the language of the account."
)


class _Item(BaseModel):
    model_config = ConfigDict(extra="forbid")

    words: str | None
    question: str = Field(min_length=1, max_length=400)


class _Missing(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: _Item
    case: _Item
    person: _Item
    worry: _Item
    least: _Item


async def find_questions(
    description: str, provider: Provider, *, model: str | None = None
) -> tuple[list[str], Usage]:
    """Returns up to five questions, or none when no reply is usable. A draft works without them.

    Raises `ValueError` for an unusable description. Lets provider errors through.
    """
    said = Account(description).said
    missing, usage = await ask(provider, _INSTRUCTIONS, said, _Missing, model=model)
    if missing is None:
        return [], usage
    items: dict[str, _Item] = {need: getattr(missing, need) for need in _NEEDS}
    wanted = (
        item.question.strip()
        for need, item in items.items()
        if need == _ALWAYS_ASKED or not is_quoted(item.words or "", said)
    )
    return list(dict.fromkeys(wanted)), usage
