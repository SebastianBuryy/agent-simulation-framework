"""Extracts structured outcomes from a finished transcript."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from convosim.analysis.agreement import (
    EVIDENCE_SCHEMAS,
    FinalProposal,
    LastAnswer,
    confirm_answer,
    evidence_needed,
    find_agreement,
    without_agreement,
)
from convosim.analysis.judge_prompts import build_judge_messages
from convosim.analysis.statements import (
    Statement,
    speakers_needed,
    statements_schema,
    without_unsaid,
)
from convosim.conversation.cleaning import strip_reasoning
from convosim.conversation.prompts import SYSTEM_SPEAKER
from convosim.models import (
    OutcomeSpec,
    OutcomeValue,
    RunAnalysis,
    Scenario,
    Turn,
    TurningPoint,
    Usage,
)
from convosim.outcomes import FIGURE_KINDS, OutcomeValidationError, validate_outcome_values
from convosim.providers.base import ChatMessage, Provider

MAX_OBJECTIONS = 3

_JSON_TYPES = {"boolean": "boolean", "number": "number", "category": "string", "text": "string"}


class _Reply(BaseModel):
    outcomes: dict[str, object]
    turning_point: TurningPoint | None
    objections: list[str]
    final_proposal: FinalProposal | None = None
    last_answer: LastAnswer | None = None
    statements: dict[str, dict[str, Statement]] = {}


class JudgeFailed(RuntimeError):
    """Raised when the judge never produced a valid reply. Carries the usage spent."""

    def __init__(self, message: str, usage: Usage) -> None:
        super().__init__(message)
        self.usage = usage


@dataclass
class JudgeResult:
    outcome_values: dict[str, OutcomeValue]
    analysis: RunAnalysis
    usage: Usage


def judge_schema(scenario: Scenario, turns: Sequence[Turn] = ()) -> dict[str, Any]:
    """Builds the JSON Schema that constrains the judge's reply about `turns`."""
    names = [outcome.name for outcome in scenario.outcomes]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "outcomes": {
                "type": "object",
                "properties": {o.name: _outcome_schema(o) for o in scenario.outcomes},
                "required": names,
                "additionalProperties": False,
            },
            "turning_point": {
                "type": ["object", "null"],
                "properties": {
                    "turn_index": {"type": "integer"},
                    "reason": {"type": "string"},
                },
                "required": ["turn_index", "reason"],
                "additionalProperties": False,
            },
            "objections": {
                "type": "array",
                "items": {"type": "string"},
                "maxItems": MAX_OBJECTIONS,
            },
        },
        "required": ["outcomes", "turning_point", "objections"],
        "additionalProperties": False,
    }
    # Models fill fields in order, so the evidence comes before the verdicts built on it.
    if statements := statements_schema(speakers_needed(scenario), turns):
        schema["properties"] = {"statements": statements, **schema["properties"]}
        schema["required"] = ["statements", *schema["required"]]
    if evidence := evidence_needed(scenario):
        schema["properties"] = {evidence: EVIDENCE_SCHEMAS[evidence], **schema["properties"]}
        schema["required"] = [evidence, *schema["required"]]
    return schema


def _outcome_schema(spec: OutcomeSpec) -> dict[str, Any]:
    schema: dict[str, Any] = {
        "type": [_JSON_TYPES[spec.type], "null"],
        "description": spec.description,
    }
    if spec.percent_above is not None:
        # Not nullable, because small models then answer null even when a figure was agreed.
        schema |= {
            "type": "object",
            "properties": {
                "figure": {"type": "number"},
                "kind": {"type": "string", "enum": list(FIGURE_KINDS)},
            },
            "required": ["figure", "kind"],
            "additionalProperties": False,
        }
    if spec.type == "category":
        schema["enum"] = [*(spec.categories or []), None]
    return schema


async def judge_run(
    scenario: Scenario,
    turns: Sequence[Turn],
    provider: Provider,
    *,
    model: str | None = None,
    max_repairs: int = 2,
) -> JudgeResult:
    """Asks the judge for the run's outcomes, retrying with the error on invalid output.

    Makes at most `1 + max_repairs` calls at temperature 0. Raises `JudgeFailed`
    when none of them yields a valid reply.
    """
    schema = judge_schema(scenario, turns)
    messages = build_judge_messages(scenario, turns)
    usage = Usage()
    error = "no attempt was made"
    for _ in range(1 + max_repairs):
        completion = await provider.complete(
            messages, model=model, temperature=0.0, json_schema=schema
        )
        usage += Usage(
            calls=1, input_tokens=completion.input_tokens, output_tokens=completion.output_tokens
        )
        try:
            values, analysis = _parse(scenario, turns, completion.text)
        except (ValueError, OutcomeValidationError) as exc:
            error = str(exc)
            messages = [
                *messages,
                ChatMessage(role="assistant", content=completion.text),
                ChatMessage(
                    role="user",
                    content=f"Your output was invalid: {error}. Return corrected JSON only.",
                ),
            ]
            continue
        return JudgeResult(outcome_values=values, analysis=analysis, usage=usage)
    raise JudgeFailed(f"Judge gave no valid reply after {usage.calls} attempts: {error}", usage)


def _parse(
    scenario: Scenario, turns: Sequence[Turn], text: str
) -> tuple[dict[str, OutcomeValue], RunAnalysis]:
    """Parses one reply. Raises `ValueError` (including JSON errors) when it is unusable."""
    reply = _Reply.model_validate_json(strip_reasoning(text).strip())
    values = validate_outcome_values(scenario.outcomes, reply.outcomes, scenario.parameter_values)
    values = without_unsaid(values, reply.statements, scenario, turns)
    agreement = None
    match evidence_needed(scenario):
        case "final_proposal":
            if "final_proposal" not in reply.model_fields_set:
                raise ValueError("final_proposal: missing, expected an object or null")
            agreement = find_agreement(reply.final_proposal, scenario, turns)
        case "last_answer":
            agreement = confirm_answer(reply.last_answer, scenario, turns, values)
        case None:
            pass
    if agreement is None:
        values = without_agreement(scenario.outcomes, values)
    objections = (item.strip() for item in reply.objections)
    analysis = RunAnalysis(
        turning_point=_in_range(reply.turning_point, turns),
        objections=[item for item in objections if item][:MAX_OBJECTIONS],
        agreement=agreement,
    )
    return values, analysis


def _in_range(point: TurningPoint | None, turns: Sequence[Turn]) -> TurningPoint | None:
    """Drops a turning point that does not refer to a spoken turn."""
    spoken = sum(1 for turn in turns if turn.speaker != SYSTEM_SPEAKER)
    if point is None or not 0 <= point.turn_index < spoken:
        return None
    return TurningPoint(turn_index=point.turn_index, reason=point.reason.strip())
