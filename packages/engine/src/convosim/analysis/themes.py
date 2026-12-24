"""Groups the objections of many conversations into a few themes that can be counted.

The model only decides which objections mean the same thing. The counting happens here.
"""

import math
from collections.abc import Iterable, Sequence
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from convosim.analysis.judge import MAX_OBJECTIONS
from convosim.conversation.cleaning import strip_reasoning
from convosim.models import Run
from convosim.providers.base import ChatMessage, Provider

MAX_THEMES = 8
_MAX_ATTEMPTS = 3
_BATCH_SIZE = 150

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


def max_calls(runs: int) -> int:
    """The most calls that grouping the objections of this many conversations can take."""
    batches = math.ceil(runs * MAX_OBJECTIONS / _BATCH_SIZE)
    return _MAX_ATTEMPTS * (batches + 1 if batches > 1 else 1)


async def group_objections(
    runs: Sequence[Run], provider: Provider, *, model: str | None = None
) -> list[ObjectionTheme]:
    """Returns the most common themes first, making at most `max_calls(len(runs))` calls.

    Falls back to the objections as worded when no reply is usable.
    Lets provider and budget errors through.
    """
    raised: dict[str, list[str]] = {}
    for run in runs:
        for objection in run.analysis.objections if run.analysis else ():
            raised.setdefault(objection, []).append(run.id)
    texts = list(raised)
    groups = await _sort(texts, provider, model)
    placed = {item for group in groups for item in group.items}
    left_out = [_Group(label=text, items=[i]) for i, text in enumerate(texts) if i not in placed]

    themes: list[ObjectionTheme] = []
    taken: set[int] = set()
    for group in _unite([*groups, *left_out]):
        items = [i for i in dict.fromkeys(group.items) if i not in taken]
        if not items:
            continue
        taken.update(items)
        examples = [texts[i] for i in items]
        run_ids = sorted({run_id for text in examples for run_id in raised[text]})
        themes.append(ObjectionTheme(label=group.label, run_ids=run_ids, examples=examples))
    themes.sort(key=lambda theme: -len(theme.run_ids))
    return themes[:MAX_THEMES]


def _unite(groups: Iterable[_Group]) -> list[_Group]:
    """Joins the groups that have the same label."""
    united: dict[str, _Group] = {}
    for group in groups:
        key = group.label.strip().casefold()
        united.setdefault(key, _Group(label=group.label, items=[])).items.extend(group.items)
    return list(united.values())


async def _sort(texts: Sequence[str], provider: Provider, model: str | None) -> list[_Group]:
    """Sorts `texts` into groups, in batches when there are too many for one prompt."""
    batches = math.ceil(len(texts) / _BATCH_SIZE)
    found: list[_Group] = []
    for first in range(batches):
        # Taking every n-th text gives each batch a share of every approach.
        for group in await _ask(texts[first::batches], provider, model):
            items = [first + i * batches for i in group.items]
            found.append(_Group(label=group.label, items=items))
    if batches < 2:
        return found
    # Every batch named its own themes, so those are sorted once more by their labels.
    found = _unite(found)
    merged = await _ask([group.label for group in found], provider, model)
    placed = {n for theme in merged for n in theme.items}
    return [
        *(
            _Group(label=theme.label, items=[i for n in theme.items for i in found[n].items])
            for theme in merged
        ),
        *(group for n, group in enumerate(found) if n not in placed),
    ]


async def _ask(texts: Sequence[str], provider: Provider, model: str | None) -> list[_Group]:
    """The groups one prompt gives, without numbers that stand for nothing."""
    if len(texts) < 2:
        return []
    listing = "\n".join(f"{index}. {text}" for index, text in enumerate(texts))
    messages: list[ChatMessage] = [
        {"role": "system", "content": _INSTRUCTIONS},
        {"role": "user", "content": listing},
    ]
    for _ in range(_MAX_ATTEMPTS):
        completion = await provider.complete(
            messages, model=model, temperature=0.0, json_schema=_SCHEMA
        )
        try:
            groups = _Reply.model_validate_json(strip_reasoning(completion.text).strip()).themes
        except ValueError as exc:
            messages = [
                *messages,
                {"role": "assistant", "content": completion.text},
                {"role": "user", "content": f"Invalid: {exc}. Return corrected JSON only."},
            ]
            continue
        return [
            _Group(label=group.label, items=[i for i in group.items if 0 <= i < len(texts)])
            for group in groups
        ]
    return []
