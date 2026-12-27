"""Two small questions about a finished form: what was made up, and what nobody would bring up.

Asked together with the form, small models ignored both. Asked about one sentence at a time, the
default local model got 31 of 33 and 24 of 25 right.
"""

import asyncio
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict

from convosim.builder.account import Account
from convosim.builder.asking import ask
from convosim.builder.form import DraftForm
from convosim.models import Usage
from convosim.providers.base import Provider

_ORIGIN = (
    "{me} wrote the account below about a conversation they are going to have. A writer then "
    "worked out a line about {other} for a rehearsal of it. Decide where the line comes from.\n"
    "- told: the account says this about {other}, in these or in other words\n"
    "- made_up: the writer had to think of it, however likely it is\n"
    "Return JSON with verdict."
)
_KIND = (
    "{me} is about to have a difficult conversation. Decide what the sentence tells.\n"
    "- manner: only what someone is like to talk to, such as how they react or behave when they "
    "are asked for something\n"
    "- fact: anything else, such as what happened, what someone did, said, wants or can offer\n"
    "Return JSON with verdict."
)


class _Origin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verdict: Literal["told", "made_up"]


class _Kind(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verdict: Literal["manner", "fact"]


async def find_guesses(
    account: Account,
    form: DraftForm,
    others: Sequence[str],
    provider: Provider,
    *,
    model: str | None = None,
) -> tuple[list[str], Usage]:
    """Returns the objections and worries of `others` that the user did not tell us."""
    me = form.main_person.name

    async def is_guess(name: str, line: str) -> tuple[bool, Usage]:
        question = f"The account:\n{account.told}\n\nThe line about {name}:\n{line}"
        instructions = _ORIGIN.format(me=me, other=name)
        origin, usage = await ask(provider, instructions, question, _Origin, model=model)
        return origin is not None and origin.verdict == "made_up", usage

    lines = [
        (other.name, line)
        for other in form.others
        if other.name in others
        for line in (other.first_objection, other.real_worry)
    ]
    checked = await asyncio.gather(*(is_guess(name, line) for name, line in lines))
    guesses = [line for (_, line), (guess, _) in zip(lines, checked, strict=True) if guess]
    return guesses, sum((usage for _, usage in checked), start=Usage())


async def without_manners(
    form: DraftForm, provider: Provider, *, model: str | None = None
) -> tuple[list[str], Usage]:
    """Returns the facts of the form, except those that only tell how someone behaves.

    Those shape the person instead. Nobody tells their coach that he keeps looking at his watch.
    """
    instructions = _KIND.format(me=form.main_person.name)
    checked = await asyncio.gather(
        *(ask(provider, instructions, fact, _Kind, model=model) for fact in form.facts)
    )
    facts = [
        fact
        for fact, (kind, _) in zip(form.facts, checked, strict=True)
        if kind is None or kind.verdict == "fact"
    ]
    return facts, sum((usage for _, usage in checked), start=Usage())
