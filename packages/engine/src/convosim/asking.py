"""Asks a model to fill in a form, and asks again when the answer does not fit."""

from collections.abc import Sequence

from pydantic import BaseModel

from convosim.conversation.cleaning import strip_reasoning
from convosim.models import Usage
from convosim.providers.base import ChatMessage, Provider

_MAX_CALLS = 3


async def ask_for[Answer: BaseModel](
    provider: Provider,
    messages: Sequence[ChatMessage],
    form: type[Answer],
    *,
    model: str | None,
    temperature: float = 0.0,
) -> tuple[Answer | None, Usage]:
    """Returns the answer, or None when no reply fits the form after a few calls."""
    conversation: list[ChatMessage] = list(messages)
    usage = Usage()
    for _ in range(_MAX_CALLS):
        completion = await provider.complete(
            conversation,
            model=model,
            temperature=temperature,
            json_schema=form.model_json_schema(),
        )
        usage += Usage(
            calls=1, input_tokens=completion.input_tokens, output_tokens=completion.output_tokens
        )
        try:
            return form.model_validate_json(strip_reasoning(completion.text).strip()), usage
        except ValueError as error:
            conversation = [
                *conversation,
                {"role": "assistant", "content": completion.text},
                {"role": "user", "content": f"Invalid: {error}. Return corrected JSON only."},
            ]
    return None, usage
