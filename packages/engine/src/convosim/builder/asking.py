"""One small question to the model, with a form for the answer."""

from pydantic import BaseModel

from convosim.conversation.cleaning import strip_reasoning
from convosim.models import Usage
from convosim.providers.base import ChatMessage, Provider

_MAX_CALLS = 3


async def ask[Answer: BaseModel](
    provider: Provider, instructions: str, question: str, form: type[Answer], *, model: str | None
) -> tuple[Answer | None, Usage]:
    """Returns the answer, or None when no reply fits the form after a few calls."""
    messages: list[ChatMessage] = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": question},
    ]
    usage = Usage()
    for _ in range(_MAX_CALLS):
        completion = await provider.complete(
            messages, model=model, temperature=0.0, json_schema=form.model_json_schema()
        )
        usage += Usage(
            calls=1, input_tokens=completion.input_tokens, output_tokens=completion.output_tokens
        )
        try:
            return form.model_validate_json(strip_reasoning(completion.text).strip()), usage
        except ValueError as error:
            messages = [
                *messages,
                {"role": "assistant", "content": completion.text},
                {"role": "user", "content": f"Invalid: {error}. Return corrected JSON only."},
            ]
    return None, usage
