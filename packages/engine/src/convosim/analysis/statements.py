"""Checks outcomes that hold only if certain people said so themselves.

Judges take one person's yes for the whole group. So for these outcomes they quote each
person first, and code decides whether anyone is missing.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from pydantic import BaseModel

from convosim.analysis.agreement import is_quoted
from convosim.models import OutcomeValue, Scenario, Turn


class Statement(BaseModel):
    """What one person said about an outcome, in their own words."""

    turn: int
    quote: str
    shows_it: bool


type Statements = Mapping[str, Mapping[str, Statement]]


def speakers_needed(scenario: Scenario) -> dict[str, list[str]]:
    """Who has to be quoted, by outcome. Leaves out anyone no longer in the scenario."""
    present = {person.name for person in scenario.counterparts}
    needed = {
        outcome.name: [name for name in outcome.said_by or [] if name in present]
        for outcome in scenario.outcomes
    }
    return {outcome: names for outcome, names in needed.items() if names}


def statements_schema(
    needed: Mapping[str, Sequence[str]], turns: Sequence[Turn]
) -> dict[str, Any] | None:
    """Asks for words from everyone needed who spoke, or returns None if nobody did.

    Only a person's own messages can be cited for them. With a free choice, the judge took one
    person's word that another agreed.
    """
    spoken = {
        name: [turn.index for turn in turns if turn.speaker == name]
        for names in needed.values()
        for name in names
    }
    people = {
        outcome: _object({name: _statement(spoken[name]) for name in names if spoken[name]})
        for outcome, names in needed.items()
        if any(spoken[name] for name in names)
    }
    return _object(people) if people else None


def _statement(own_turns: list[int]) -> dict[str, Any]:
    return _object(
        {
            "turn": {"type": "integer", "enum": own_turns},
            "quote": {"type": "string"},
            "shows_it": {"type": "boolean"},
        }
    )


def without_unsaid(
    values: dict[str, OutcomeValue],
    statements: Statements,
    scenario: Scenario,
    turns: Sequence[Turn],
) -> dict[str, OutcomeValue]:
    """Turns true into false wherever someone who had to say so did not.

    Raises `ValueError`, phrased for the judge, when words are missing or are not that person's.
    """
    checked = dict(values)
    for outcome, names in speakers_needed(scenario).items():
        if values[outcome] is True:
            given = statements.get(outcome, {})
            shown = [_shows_it(outcome, name, given.get(name), turns) for name in names]
            checked[outcome] = all(shown)
    return checked


def _shows_it(outcome: str, name: str, statement: Statement | None, turns: Sequence[Turn]) -> bool:
    said = {turn.index: turn.text for turn in turns if turn.speaker == name}
    if not said:
        return False
    if statement is None or statement.turn not in said:
        raise ValueError(f"statements.{outcome}.{name}: cite a message by {name}")
    if not is_quoted(statement.quote, said[statement.turn]):
        raise ValueError(
            f"statements.{outcome}.{name}: the quote does not appear in #{statement.turn}. "
            "Copy the words exactly"
        )
    return statement.shows_it


def _object(properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }
