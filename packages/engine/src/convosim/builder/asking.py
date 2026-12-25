"""One small question to the model, with a form for the answer."""

from pydantic import BaseModel

from convosim.asking import ask_for
from convosim.models import Usage
from convosim.providers.base import Provider


async def ask[Answer: BaseModel](
    provider: Provider, instructions: str, question: str, form: type[Answer], *, model: str | None
) -> tuple[Answer | None, Usage]:
    """Returns the answer, or None when no reply fits the form after a few calls."""
    return await ask_for(
        provider,
        [{"role": "system", "content": instructions}, {"role": "user", "content": question}],
        form,
        model=model,
    )
