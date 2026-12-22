"""Validation and coercion of the outcome values a judge returns."""

import math
from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel

from convosim.models import OutcomeSpec, OutcomeValue, ParamValue

FIGURE_KINDS = ("percent", "new_total", "increase")
"""How people can state a rise: 12 (percent), 78,400 in total, or 8,400 more."""

_TRUE_WORDS = frozenset({"true", "yes"})
_FALSE_WORDS = frozenset({"false", "no"})
_STRIPPED_NUMBER_CHARS = str.maketrans("", "", ",%£$€ \t\n")


class _Figure(BaseModel):
    figure: float | str
    kind: Literal["percent", "new_total", "increase"]


class OutcomeValidationError(ValueError):
    """Lists every invalid outcome, phrased so it can be sent back to the judge."""


def validate_outcome_values(
    specs: Sequence[OutcomeSpec],
    raw: Mapping[str, object],
    parameters: Mapping[str, ParamValue] | None = None,
) -> dict[str, OutcomeValue]:
    """Coerces raw judge output to the declared outcome types.

    `parameters` holds the bases of `percent_above` outcomes. A null value is always
    accepted. Keys without a spec are dropped. Raises `OutcomeValidationError`
    describing all problems at once.
    """
    values: dict[str, OutcomeValue] = {}
    problems: list[str] = []
    for spec in specs:
        if spec.name not in raw:
            problems.append(f"{spec.name}: missing, expected {_expectation(spec)}")
            continue
        try:
            values[spec.name] = _coerce(spec, raw[spec.name], parameters or {})
        except ValueError:
            problems.append(
                f"{spec.name}: {raw[spec.name]!r} is invalid, expected {_expectation(spec)}"
            )
    if problems:
        raise OutcomeValidationError("Invalid outcome values:\n" + "\n".join(problems))
    return values


def _expectation(spec: OutcomeSpec) -> str:
    if spec.type == "category":
        return f"one of: {', '.join(spec.categories or [])}"
    if spec.percent_above is not None:
        kinds = ", ".join(FIGURE_KINDS)
        return f"an object with a figure and a kind ({kinds}) that make a percentage{_range(spec)}"
    if spec.type == "number":
        return f"a number{_range(spec)}"
    return {"boolean": "true or false", "text": "text"}[spec.type]


def _range(spec: OutcomeSpec) -> str:
    match spec.min, spec.max:
        case None, None:
            return ""
        case low, None:
            return f" of at least {low:g}"
        case None, high:
            return f" of at most {high:g}"
        case low, high:
            return f" from {low:g} to {high:g}"


def _to_percent(value: object, base: float) -> float:
    """Works out how far above `base` a stated figure is, in percent."""
    stated = _Figure.model_validate(value)
    figure = _to_number(stated.figure)
    match stated.kind:
        case "percent":
            percent = figure
        case "increase":
            percent = figure / base * 100
        case "new_total":
            percent = (figure - base) / base * 100
    # Rounded so that a target that was met exactly also compares as met.
    return round(percent, 2)


def _coerce(spec: OutcomeSpec, value: object, parameters: Mapping[str, ParamValue]) -> OutcomeValue:
    if value is None:
        return None
    if spec.percent_above is not None:
        base = _to_number(parameters.get(spec.percent_above))
        return _in_range(_to_percent(value, base), spec)
    match spec.type:
        case "boolean":
            return _to_bool(value)
        case "number":
            return _in_range(_to_number(value), spec)
        case "category":
            return _to_category(value, spec.categories or [])
        case "text":
            return _to_text(value)


def _to_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        word = value.strip().lower()
        if word in _TRUE_WORDS:
            return True
        if word in _FALSE_WORDS:
            return False
    raise ValueError(value)


def _to_number(value: object) -> float:
    if isinstance(value, bool):
        raise ValueError(value)
    if isinstance(value, int | float):
        number = float(value)
    elif isinstance(value, str):
        number = float(value.translate(_STRIPPED_NUMBER_CHARS))
    else:
        raise ValueError(value)
    if not math.isfinite(number):
        raise ValueError(value)
    return number


def _in_range(number: float, spec: OutcomeSpec) -> float:
    if spec.min is not None and number < spec.min:
        raise ValueError(number)
    if spec.max is not None and number > spec.max:
        raise ValueError(number)
    return number


def _to_category(value: object, categories: Sequence[str]) -> str:
    if isinstance(value, str):
        wanted = value.strip().casefold()
        for category in categories:
            if category.casefold() == wanted:
                return category
    raise ValueError(value)


def _to_text(value: object) -> str:
    if isinstance(value, str):
        return value
    raise ValueError(value)
