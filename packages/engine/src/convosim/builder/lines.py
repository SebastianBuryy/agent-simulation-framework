"""Finds what the user's side can bring up with each of the others.

As fields of the form these came out in the wrong voice. Filling in the photographer's
objection, the model went on to write the photographer's excuse and gave it to the client.
Here it works for one side only.

It gives a fact and an offer, not finished sentences. Asked for those as well, small models
wrote "I am committed to finding a solution" and left the fact and the offer out of them.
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
    "- offer: one concrete thing that {me} can do, give or accept to ease {other}'s real worry, "
    "as {me} would say it to {other}, with 'I' and 'you'. It makes sense in this situation and "
    "{other} can hold {me} to it. {me} still gets everything in the goal, so never offer to take "
    "less money, a later date or only a part. Being committed, understanding or supportive "
    "is not an offer. If the account already has an offer, use that one.\n"
    "Each is one or two sentences. Do not make up facts, names or appointments, and do not claim "
    "that anything has been done or agreed unless the account says so. Write in the language of "
    "{me}'s account.\n"
    "Return JSON with fact and offer."
)


class Lines(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact: str = Field(min_length=1)
    offer: str = Field(min_length=1)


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
            f"{other.name}'s real worry: {other.real_worry}",
        ]
    )
    instructions = _INSTRUCTIONS.format(me=me, other=other.name)
    return await ask(provider, instructions, question, Lines, model=model)
