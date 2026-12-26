"""Loading, saving and parameterising scenario files."""

import math
import re
from collections.abc import Iterator, Mapping
from pathlib import Path

import yaml
from pydantic import ValidationError

from convosim.models import Parameter, ParamValue, Persona, Scenario, Strategy

PLACEHOLDER = re.compile(r"\{\{\s*([a-z][a-z0-9_]*)\s*\}\}")


class ScenarioError(ValueError):
    """A scenario file or parameter value is invalid."""


def load_scenario(path: Path) -> Scenario:
    """Reads and validates a scenario file."""
    try:
        return scenario_from_yaml(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ScenarioError(f"{path}: cannot read scenario: {exc.strerror or exc}") from exc
    except ScenarioError as exc:
        raise ScenarioError(f"{path}: {exc}") from exc


def scenario_from_yaml(text: str) -> Scenario:
    """Parses and validates scenario YAML."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ScenarioError(f"invalid YAML: {exc}") from exc
    try:
        return Scenario.model_validate(data)
    except ValidationError as exc:
        raise ScenarioError(str(exc)) from exc


def scenario_to_yaml(s: Scenario) -> str:
    """Serialises a scenario to YAML that round-trips through `scenario_from_yaml`."""
    return yaml.safe_dump(
        s.model_dump(mode="json", exclude_defaults=False),
        sort_keys=False,
        allow_unicode=True,
    )


def parse_param_value(p: Parameter, raw: str) -> ParamValue:
    """Converts user input (for example from the command line) into a parameter value."""
    text = raw.strip()
    match p.type:
        case "number":
            try:
                value = float(text.replace(",", ""))
            except ValueError:
                raise ScenarioError(f"parameter '{p.name}' expects a number, got '{raw}'") from None
            return _check_value(p, value)
        case "choice":
            return _check_value(p, text)
        case "text":
            return text


def resolve_parameters(s: Scenario, values: Mapping[str, ParamValue]) -> Scenario:
    """Returns a copy of the scenario with parameters fixed and placeholders substituted.

    A scenario without parameters, such as a draft, has no placeholders. Braces in it are text.
    """
    declared = {p.name: p for p in s.parameters}
    unknown = sorted((set(values) | set(s.parameter_values)) - declared.keys())
    if unknown:
        raise ScenarioError(f"unknown parameter(s): {', '.join(unknown)}")

    merged: dict[str, ParamValue] = {p.name: p.default for p in s.parameters}
    merged.update(s.parameter_values)
    merged.update(values)
    resolved = {name: _check_value(declared[name], value) for name, value in merged.items()}

    def fill(text: str) -> str:
        def replace(match: re.Match[str]) -> str:
            name = match.group(1)
            if name not in resolved:
                raise ScenarioError(f"unknown placeholder '{{{{{name}}}}}'")
            return _render(resolved[name])

        return PLACEHOLDER.sub(replace, text) if declared else text

    def fill_persona(p: Persona) -> Persona:
        return p.model_copy(
            update={
                "public_profile": fill(p.public_profile),
                "private_brief": fill(p.private_brief),
                "reason": fill(p.reason),
                "worry": fill(p.worry),
                "moods": [fill(m) for m in p.moods],
            }
        )

    def fill_strategy(st: Strategy) -> Strategy:
        return st.model_copy(update={"instructions": fill(st.instructions)})

    return s.model_copy(
        update={
            "situation": fill(s.situation),
            "protagonist": fill_persona(s.protagonist),
            "counterparts": [fill_persona(c) for c in s.counterparts],
            "strategies": [fill_strategy(st) for st in s.strategies],
            "outcomes": [
                o.model_copy(update={"description": fill(o.description)}) for o in s.outcomes
            ],
            "compromise": s.compromise
            and s.compromise.model_copy(update={"statement": fill(s.compromise.statement)}),
            "parameter_values": resolved,
        }
    )


def is_resolved(s: Scenario) -> bool:
    """Whether every parameter has a value and no placeholder is left in the scenario text."""
    if not s.parameters:
        return True
    if any(p.name not in s.parameter_values for p in s.parameters):
        return False
    # Braces that someone typed into a value are text, not something left to fill in.
    typed = " ".join(value for value in s.parameter_values.values() if isinstance(value, str))
    left = (match for text in _substituted_texts(s) for match in PLACEHOLDER.finditer(text))
    return all(match.group() in typed for match in left)


def _substituted_texts(s: Scenario) -> Iterator[str]:
    yield s.situation
    for persona in s.participants():
        yield persona.public_profile
        yield persona.private_brief
        yield persona.reason
        yield persona.worry
        yield from persona.moods
    for strategy in s.strategies:
        yield strategy.instructions
    for outcome in s.outcomes:
        yield outcome.description
    if s.compromise:
        yield s.compromise.statement


def _check_value(p: Parameter, value: ParamValue) -> ParamValue:
    """Validates a value against the parameter and returns its canonical form."""
    if p.type == "number":
        if isinstance(value, str):
            raise ScenarioError(f"parameter '{p.name}' expects a number, got '{value}'")
        number = float(value)
        if not math.isfinite(number):
            raise ScenarioError(f"parameter '{p.name}' must be a finite number, got '{value}'")
        if p.min is not None and number < p.min:
            raise ScenarioError(f"parameter '{p.name}' must be at least {p.min:g}, got {number:g}")
        if p.max is not None and number > p.max:
            raise ScenarioError(f"parameter '{p.name}' must be at most {p.max:g}, got {number:g}")
        return number
    if not isinstance(value, str):
        raise ScenarioError(f"parameter '{p.name}' expects text, got {value:g}")
    if p.type == "choice":
        choices = p.choices or []
        for choice in choices:
            if choice.casefold() == value.strip().casefold():
                return choice
        raise ScenarioError(
            f"parameter '{p.name}' must be one of: {', '.join(choices)}. Got '{value}'"
        )
    return value


def _render(value: ParamValue) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)
