"""Two small questions about a finished form: what was made up, and what is no argument.

Asked together with the form, models ignored both. They get them right when asked about one
sentence at a time. See `docs/lessons.md` for how often.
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
    "worked out a line about {name} for a rehearsal of it. Decide where the line comes from.\n"
    "- told: the account says this about {name}, in these or in other words\n"
    "- made_up: the writer had to think of it, however likely it is\n"
    "Return JSON with verdict."
)
_KIND = (
    "{me} is about to have a difficult conversation with {others}.\n"
    "What {me} wants from it: {goal}\n"
    "Decide what the sentence tells.\n"
    "- manner: only what someone is like to talk to, such as how they react or behave when they "
    "are asked for something\n"
    "- who: only who someone is, such as their name, their job or how they are related\n"
    "- wish: only what {me} wants or is going to ask for\n"
    "- against: only why {others} is against it, or what {others} thinks or wants\n"
    "- fact: anything else, such as what happened, what someone did, promised or agreed to, what "
    "something costs, or what {me} can offer\n"
    "Return JSON with verdict."
)


class _Origin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verdict: Literal["told", "made_up"]


class _Kind(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verdict: Literal["manner", "who", "wish", "against", "fact"]


async def find_guesses(
    account: Account,
    form: DraftForm,
    others: Sequence[str],
    provider: Provider,
    *,
    model: str | None = None,
) -> tuple[list[str], Usage]:
    """Returns the objections and worries of `others` that the user did not tell us."""
    lines = [
        (other.name, line)
        for other in form.others
        if other.name in others
        for line in (other.first_objection, other.real_worry)
    ]
    me = form.main_person.name
    checked = await asyncio.gather(
        *(_is_made_up(line, name, me, account, provider, model) for name, line in lines)
    )
    guesses = [line for (_, line), (guess, _) in zip(lines, checked, strict=True) if guess]
    return guesses, sum((usage for _, usage in checked), start=Usage())


async def to_bring_up(
    facts: Sequence[str],
    account: Account,
    form: DraftForm,
    others: Sequence[str],
    provider: Provider,
    *,
    model: str | None = None,
) -> tuple[list[str], Usage]:
    """Returns those of `facts` that the user told us and could use to convince `others`.

    How someone behaves shapes that person instead, and nobody tells their coach that he coaches
    the team. When none of it is an argument, what the user told us is all there is to talk about.
    """
    me = form.main_person.name
    instructions = _KIND.format(me=me, others=" and ".join(others), goal=form.goal.statement)
    made_up, kinds = await asyncio.gather(
        asyncio.gather(*(_is_made_up(fact, me, me, account, provider, model) for fact in facts)),
        asyncio.gather(*(ask(provider, instructions, fact, _Kind, model=model) for fact in facts)),
    )
    told = [
        (fact, kind)
        for fact, (is_made_up, _), (kind, _) in zip(facts, made_up, kinds, strict=True)
        if not is_made_up
    ]
    arguments = [fact for fact, kind in told if kind is None or kind.verdict == "fact"]
    usage = sum((spent for _, spent in [*made_up, *kinds]), start=Usage())
    return arguments or [fact for fact, _ in told], usage


async def _is_made_up(
    line: str, about: str, me: str, account: Account, provider: Provider, model: str | None
) -> tuple[bool, Usage]:
    question = f"The account:\n{account.told}\n\nThe line about {about}:\n{line}"
    instructions = _ORIGIN.format(me=me, name=about)
    origin, usage = await ask(provider, instructions, question, _Origin, model=model)
    return origin is not None and origin.verdict == "made_up", usage
