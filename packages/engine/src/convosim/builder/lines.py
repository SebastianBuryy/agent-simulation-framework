"""Finds what the user's side can bring up with each of the others.

As fields of the form these came out in the wrong voice. Filling in the photographer's
objection, the model went on to write the photographer's excuse and gave it to the client.
Here it works for one side only.

It gives facts, not finished sentences or an offer. Given an offer that fitted the other person's
worry, the user's side no longer had to find out what the worry was, and every approach worked.
"""

from pydantic import BaseModel, ConfigDict, Field

from convosim.builder.asking import ask
from convosim.builder.form import DraftForm, Other
from convosim.models import Usage
from convosim.providers.base import Provider

_INSTRUCTIONS = (
    "You help {me} prepare for a difficult conversation with {other}. You are on {me}'s side, "
    "never on {other}'s.\n"
    "- fact: the one or two facts in {me}'s account that count most against {other}'s objection, "
    "with their figures and dates. A solution that {me} already has counts more than a complaint. "
    "Write about everyone by name.\n"
    "Do not make up facts, names or appointments, and do not claim "
    "that anything has been done or agreed unless the account says so. Write in the language of "
    "{me}'s account.\n"
    "Return JSON with fact."
)


class Lines(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact: str = Field(min_length=1)


async def write_lines(
    description: str, form: DraftForm, other: Other, provider: Provider, *, model: str | None = None
) -> tuple[Lines | None, Usage]:
    me = form.main_person.name
    question = "\n".join(
        [
            f"{other.name} is {other.role}.",
            # The user's own words. The form's list of facts can miss the best argument.
            f"What {me} said about it:\n{description}\n",
            f"What {me} wants, and why: {form.main_person.private_facts}",
            f"{me}'s goal: {form.goal.statement}",
            f"{other.name}'s objection: {other.first_objection}",
        ]
    )
    instructions = _INSTRUCTIONS.format(me=me, other=other.name)
    return await ask(provider, instructions, question, Lines, model=model)
