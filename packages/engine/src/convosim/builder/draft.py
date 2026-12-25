"""Drafts a scenario from a plain description."""

import asyncio
import re
from dataclasses import dataclass

from convosim.analysis.agreement import is_quoted
from convosim.builder.assemble import to_convince, to_scenario, with_real_name
from convosim.builder.figures import invented_figures
from convosim.builder.form import DraftForm, field_guide
from convosim.builder.lines import Lines, write_lines
from convosim.conversation.cleaning import strip_reasoning
from convosim.models import Scenario, Usage
from convosim.providers.base import ChatMessage, Provider

MAX_CALLS = 3
MAX_DESCRIPTION = 4000

_INSTRUCTIONS = (
    "Someone is about to have a difficult conversation and wants to rehearse it with simulated "
    "people. Turn their description into a rehearsal. The person describing it is "
    "main_person in the form.\n"
    "Write about everyone by name, in the third person. Never write 'you' or 'I', because it is "
    "unclear who that is.\n"
    "Keep every name, number, date and fact they give, and never contradict them. Invent "
    "plausible details only where the description is silent. If they give no name for themselves "
    "or someone else, pick an ordinary first name. Refer to a person as they, unless the "
    "description says otherwise.\n"
    "The others are everybody the description says will be there. First comes whoever has to be "
    "told, asked or convinced. Do not add people the description does not mention.\n"
    "The others are realistic. They have a sensible reason to resist and do not give in at once, "
    "but something specific and achievable would change their mind.\n"
    "The approaches are different ways for main_person to handle the same conversation. They must "
    "differ in what they open with and lean on, and each must be something a reasonable person "
    "would try. Write them as instructions, such as 'Open with the figures'.\n"
    "Be concrete and plain."
)
# Said last. Anywhere earlier, the English examples turned a Spanish draft into English.
_LANGUAGE = "(Fill in every field in the language that the description above is written in.)"


# Common words that are not also words of German, Spanish, French or Italian.
_ENGLISH = {
    *("the", "and", "to", "of", "with", "for", "my", "is", "it", "that", "this"),
    *("she", "they", "have", "want", "by", "agrees", "agreed"),
}
# Fewer words than this can be English without any of those, as in "Tom owes me money".
_ENOUGH_WORDS = 8

_NO_LINES = Lines(fact="-", offer="-")


class DraftFailed(RuntimeError):
    """Raised when no usable draft was produced. Carries the usage spent."""

    def __init__(self, message: str, usage: Usage) -> None:
        super().__init__(message)
        self.usage = usage


@dataclass
class DraftResult:
    scenario: Scenario
    usage: Usage


async def draft_scenario(
    description: str, provider: Provider, *, model: str | None = None
) -> DraftResult:
    """Turns a description into a scenario, making at most `MAX_CALLS` calls
    for the form. Each person to convince then takes one small question.

    Raises `ValueError` for an unusable description and `DraftFailed` when no reply
    is valid. Lets provider errors through.
    """
    description = description.strip()
    if not description:
        raise ValueError("describe the conversation first")
    if len(description) > MAX_DESCRIPTION:
        raise ValueError(f"the description is longer than {MAX_DESCRIPTION:,} characters")

    messages: list[ChatMessage] = [
        {
            "role": "system",
            "content": f"{_INSTRUCTIONS}\n\nThe fields:\n{field_guide()}",
        },
        {"role": "user", "content": f"{description}\n\n{_LANGUAGE}"},
    ]
    schema = DraftForm.model_json_schema()
    usage = Usage()
    error = ""
    for _ in range(MAX_CALLS):
        completion = await provider.complete(
            messages, model=model, temperature=0.4, json_schema=schema
        )
        usage += Usage(
            calls=1, input_tokens=completion.input_tokens, output_tokens=completion.output_tokens
        )
        try:
            form = with_real_name(
                DraftForm.model_validate_json(strip_reasoning(completion.text).strip())
            )
            _drop_unsaid_least(form, description)
            _check_figures(form, description)
            _check_language(form, description)
            # Finds what is wrong with the form while it can still be sent back.
            to_scenario(form, {other.name: _NO_LINES for other in to_convince(form)})
        except ValueError as exc:
            error = str(exc)
            messages = [
                *messages,
                {"role": "assistant", "content": completion.text},
                {
                    "role": "user",
                    "content": f"Your output was invalid: {error}. Return corrected JSON only.",
                },
            ]
            continue
        return await _finished(description, form, provider, model, usage)
    raise DraftFailed(f"no usable draft after {usage.calls} attempts: {error}", usage)


def _drop_unsaid_least(form: DraftForm, description: str) -> None:
    """Only the user can say what they would settle for. They can still add it to the draft."""
    if not is_quoted(form.goal.settling_words or "", description):
        form.goal.least = None


def _check_figures(form: DraftForm, description: str) -> None:
    """Raises `ValueError` when the goal names a figure that the user did not."""
    wanted = f"{form.goal.statement} {form.goal.least or ''}"
    if invented := invented_figures(wanted, description):
        raise ValueError(
            f"goal: the description never says {' or '.join(invented)}. Write figures "
            "exactly as the description does, and leave out any that it does not give"
        )


def _check_language(form: DraftForm, description: str) -> None:
    """Raises `ValueError` for an English goal when the description is not in English.

    Small models slip into the language of their instructions, and into no other.
    """
    words = _words(description)
    is_foreign = len(words) >= _ENOUGH_WORDS and _ENGLISH.isdisjoint(words)
    if is_foreign and len(_ENGLISH.intersection(_words(form.goal.statement))) > 1:
        raise ValueError(
            "goal.statement: is in English, but the description is not. Write every field in "
            "the language of the description"
        )


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


async def _finished(
    description: str, form: DraftForm, provider: Provider, model: str | None, usage: Usage
) -> DraftResult:
    """Writes what the user can say to each person, then builds the scenario.

    `usage` is what the form has cost so far.
    """
    others = to_convince(form)
    written = await asyncio.gather(
        *(write_lines(description, form, other, provider, model=model) for other in others)
    )
    usage = sum((spent for _, spent in written), start=usage)
    lines = {other.name: said for other, (said, _) in zip(others, written, strict=True) if said}
    if len(lines) < len(others):
        raise DraftFailed("no usable lines for the user's side", usage)
    return DraftResult(to_scenario(form, lines), usage)
