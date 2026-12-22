"""Groups the objections of many conversations into a few themes that can be counted.

The model only decides which objections mean the same thing. The counting happens here.
"""

from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from convosim.conversation.cleaning import strip_reasoning
from convosim.models import Run
from convosim.providers.base import ChatMessage, Provider

MAX_THEMES = 8
MAX_CALLS = 3
_MAX_OBJECTIONS = 150

_INSTRUCTIONS = (
    "You are sorting objections that people raised in different runs of the same conversation. "
    "Group the ones that express the same underlying concern, even when the wording differs. "
    f"Use between 2 and {MAX_THEMES} themes. Label each with a plain phrase of two to six words, "
    "such as 'No budget this quarter'. List each objection's number in exactly one theme."
)
_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "themes": {
            "type": "array",
            "maxItems": MAX_THEMES,
            "items": {
                "type": "object",
                "properties": {
                    "label": {"type": "string"},
                    "items": {"type": "array", "items": {"type": "integer"}},
                },
                "required": ["label", "items"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["themes"],
    "additionalProperties": False,
}


class ObjectionTheme(BaseModel):
    """A concern and the conversations in which it came up."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    label: str
    run_ids: list[str]
    examples: list[str]


class _Group(BaseModel):
    label: str = Field(min_length=1)
    items: list[int]


class _Reply(BaseModel):
    themes: list[_Group]


async def group_objections(
    runs: Sequence[Run], provider: Provider, *, model: str | None = None
) -> list[ObjectionTheme]:
    """Returns the most common themes first, making at most `MAX_CALLS` calls.

    Falls back to the objections as worded when no reply is usable.
    Lets provider and budget errors through.
    """
    raised: dict[str, list[str]] = {}
    for run in runs:
        for objection in run.analysis.objections if run.analysis else ():
            raised.setdefault(objection, []).append(run.id)
    texts = list(raised)[:_MAX_OBJECTIONS]
    groups = await _ask(texts, provider, model) if len(texts) > 1 else []

    themes: list[ObjectionTheme] = []
    taken: set[int] = set()
    singles = [_Group(label=text, items=[index]) for index, text in enumerate(texts)]
    for group in [*groups, *singles]:
        items = [i for i in dict.fromkeys(group.items) if 0 <= i < len(texts) and i not in taken]
        if not items:
            continue
        taken.update(items)
        examples = [texts[i] for i in items]
        run_ids = sorted({run_id for text in examples for run_id in raised[text]})
        themes.append(ObjectionTheme(label=group.label, run_ids=run_ids, examples=examples))
    themes.sort(key=lambda theme: -len(theme.run_ids))
    return themes[:MAX_THEMES]


async def _ask(texts: Sequence[str], provider: Provider, model: str | None) -> list[_Group]:
    listing = "\n".join(f"{index}. {text}" for index, text in enumerate(texts))
    messages: list[ChatMessage] = [
        {"role": "system", "content": _INSTRUCTIONS},
        {"role": "user", "content": listing},
    ]
    for _ in range(MAX_CALLS):
        completion = await provider.complete(
            messages, model=model, temperature=0.0, json_schema=_SCHEMA
        )
        try:
            return _Reply.model_validate_json(strip_reasoning(completion.text).strip()).themes
        except ValueError as exc:
            messages = [
                *messages,
                {"role": "assistant", "content": completion.text},
                {"role": "user", "content": f"Invalid: {exc}. Return corrected JSON only."},
            ]
    return []
