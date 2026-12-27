"""A deterministic in-process provider for tests and offline demos."""

import hashlib
import json
import re
from collections.abc import Callable, Sequence
from itertools import pairwise
from typing import Any

from convosim.conversation.cleaning import END_MARKER
from convosim.providers.base import ChatMessage, Completion, ProviderConfig

Responder = Callable[[Sequence[ChatMessage], str | None, dict[str, Any] | None], str]

_END_AFTER_TURNS = 6
_TURN_LINE = re.compile(r"^[^:\n]{1,40}: ", re.MULTILINE)
_JUDGE_LINE = re.compile(r"^#(\d+) ([^:\[\n]+): (.+)$", re.MULTILINE)
_SENTENCES = (
    "I hear you, and I want to find something that works for both of us.",
    "Let me explain where I am coming from on this.",
    "That is a fair point, though I still have some concerns.",
    "Can we talk about what is realistic here?",
    "I would like to move this forward if we can agree on the basics.",
    "Here is what I can offer, and I hope it helps.",
)
_CONCERNS = ("The timing is wrong", "It costs too much", "Others would want the same")

FAKE_CONFIG = ProviderConfig(name="fake", kind="local", base_url="fake://", model="fake")


_DRAFT: dict[str, Any] = {
    "facts": ["Tom has not paid for three months", "The three bills come to 340 euro"],
    "title": "Ask for the money back",
    "situation": "Alex and Tom share a flat. Tom has not paid his share of the bills since autumn.",
    "main_person": {
        "name": "Alex",
        "role": "Flatmate",
        "background": "Pays the bills and is easy to live with.",
        "wants": "Alex wants the money back.",
        "why_words": None,
        "why": None,
    },
    "others": [
        {
            "name": "Tom",
            "role": "Flatmate",
            "background": "Works shifts at a restaurant.",
            "wants": "Tom wants to keep the peace and not talk about money.",
            "first_objection": "Tom thinks the bills were higher than they should be.",
            "real_worry": "Tom is afraid that Alex wants him to move out.",
            "on_main_persons_side": False,
            "has_to_agree": True,
            "moods": ["tired after a late shift", "cheerful, with friends coming over"],
            "warmth": 4,
            "patience": 2,
            "openness": 3,
            "directness": 2,
            "joins_later": False,
        }
    ],
    "approaches": [
        {"name": "Figures first", "instructions": "Open with the amount and the unpaid months."},
        {"name": "Ask what is wrong", "instructions": "Ask how things are before the money."},
    ],
    "goal": {
        "either_would_do": False,
        "parts": ["A date for the money"],
        "statement": "Tom agreed to a date for paying Alex back",
        "settling_words": None,
        "least": None,
        "needs_agreement": True,
    },
    "endings_if_met": ["Date agreed"],
    "ending_without_agreement": "No agreement",
    "endings_if_not": ["Put off", "Argument"],
}
"""What the scripted provider drafts, whatever the description says."""

_QUESTIONS = {
    "reason": "What has Tom said about the money so far?",
    "case": "What else do you know or can you offer that would help?",
    "person": "How does Tom usually react when you ask him for something?",
    "worry": "What do you think might worry Tom about it?",
    "least": "If Tom says no, what would you still be happy with?",
}
_LINES = {
    "fact": "The three bills come to 340 euro, and Tom could pay 170 now and 170 next month.",
}


def _digest(messages: Sequence[ChatMessage]) -> int:
    payload = json.dumps(list(messages), sort_keys=True).encode()
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def _fake_value(spec: dict[str, Any], seed: int) -> Any:
    types = spec.get("type", [])
    kinds = {types} if isinstance(types, str) else set(types)
    if enum := [value for value in spec.get("enum", []) if value is not None]:
        return enum[seed % len(enum)]
    if "object" in kinds:
        # A figure that code turns into a percentage.
        return {"figure": 5 + seed % 16, "kind": "percent"}
    if "boolean" in kinds:
        return seed % 2 == 0
    if "number" in kinds or "integer" in kinds:
        return 5 + seed % 16
    return "n/a"


def _fake_proposal(transcript: str) -> dict[str, Any] | None:
    """Cites the last reply between the opening speaker and anyone else as an acceptance."""
    lines = _JUDGE_LINE.findall(transcript)
    for (first, proposer, _), (second, accepter, text) in reversed(list(pairwise(lines))):
        if (proposer == lines[0][1]) != (accepter == lines[0][1]):
            return {
                "terms": "What was proposed",
                "proposal_turn": int(first),
                "reply_turn": int(second),
                "reply_quote": text,
                "reply": "accepted",
            }
    return None


def _fake_answer(transcript: str) -> dict[str, Any]:
    """Cites the last line by anyone but the opening speaker."""
    lines = _JUDGE_LINE.findall(transcript)
    answers = [(int(turn), text) for turn, speaker, text in lines if speaker != lines[0][1]]
    turn, quote = answers[-1] if answers else (0, "")
    return {"turn": turn, "quote": quote}


def _fake_statement(transcript: str, name: str) -> dict[str, Any]:
    """Cites the last line by `name`."""
    lines = [
        (int(turn), text)
        for turn, speaker, text in _JUDGE_LINE.findall(transcript)
        if speaker == name
    ]
    turn, quote = lines[-1] if lines else (0, "")
    return {"turn": turn, "quote": quote, "shows_it": True}


def _structured_reply(schema: dict[str, Any], seed: int, transcript: str) -> str:
    properties = schema.get("properties", {})
    if "approaches" in properties:
        return json.dumps(_DRAFT)
    if "least" in properties:
        missing = {need: {"words": None, "question": ask} for need, ask in _QUESTIONS.items()}
        return json.dumps(missing)
    if "fact" in properties:
        return json.dumps(_LINES)
    if "presses" in properties:
        # Nobody in a demo is only pushy, and every other answer comes up half of the time.
        answers = {name: (seed >> place) % 2 == 0 for place, name in enumerate(properties)}
        return json.dumps(answers | {"presses": False})
    if "themes" in properties:
        return json.dumps({"themes": []})
    if "exchange" in properties:
        # The first exchange is its number and three messages, each on a line of its own.
        said = transcript.splitlines()[2].partition(": ")[2]
        return json.dumps({"exchange": 0, "key": re.split(r"(?<=[.?!]) ", said)[0]})
    if "verdict" in properties:
        verdicts = properties["verdict"]["enum"]
        if "told" in verdicts and f"about {_DRAFT['main_person']['name']}:" in transcript:
            # The user knows their own side. What the draft says about the others is a guess.
            return json.dumps({"verdict": "told"})
        # An exchange is always good enough for a demo.
        good = ("raised", "agrees", "accepts", "calm", "not_yet", "clear", "fact", "made_up")
        return json.dumps({"verdict": next(v for v in good if v in verdicts)})
    outcome_specs = properties.get("outcomes", {}).get("properties", {})
    outcomes = {
        name: _fake_value(spec, seed + index)
        for index, (name, spec) in enumerate(outcome_specs.items())
    }
    indices = [int(index) for index, _, _ in _JUDGE_LINE.findall(transcript)]
    reply: dict[str, Any] = {
        "outcomes": outcomes,
        "turning_point": {
            "turn_index": indices[seed % len(indices)] if indices else 0,
            "reason": "The conversation shifted when both sides named their limits.",
        },
        "objections": [text for index, text in enumerate(_CONCERNS) if (seed >> index) % 3 == 0],
    }
    if "final_proposal" in properties:
        reply["final_proposal"] = _fake_proposal(transcript) if seed % 2 == 0 else None
    if "statements" in properties:
        reply["statements"] = {
            outcome: {name: _fake_statement(transcript, name) for name in people["properties"]}
            for outcome, people in properties["statements"]["properties"].items()
        }
    if "last_answer" in properties:
        reply["last_answer"] = _fake_answer(transcript)
    return json.dumps(reply)


def _participant_reply(messages: Sequence[ChatMessage], seed: int) -> str:
    last = messages[-1]["content"] if messages else ""
    first = _SENTENCES[seed % len(_SENTENCES)]
    second = _SENTENCES[(seed // len(_SENTENCES)) % len(_SENTENCES)]
    text = first if first == second else f"{first} {second}"
    if len(_TURN_LINE.findall(last)) >= _END_AFTER_TURNS:
        text = f"{text} {END_MARKER}"
    return text


def default_fake_responder(
    messages: Sequence[ChatMessage],
    model: str | None,
    json_schema: dict[str, Any] | None,
) -> str:
    seed = _digest(messages)
    if json_schema is not None:
        return _structured_reply(json_schema, seed, messages[-1]["content"] if messages else "")
    return _participant_reply(messages, seed)


class FakeProvider:
    def __init__(
        self,
        responder: Responder | None = None,
        config: ProviderConfig | None = None,
    ) -> None:
        self.config = config or FAKE_CONFIG
        self._responder = responder or default_fake_responder
        self.calls: list[tuple[list[ChatMessage], dict[str, Any] | None]] = []

    async def aclose(self) -> None:
        """Nothing to release."""

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        temperature: float = 0.8,
        json_schema: dict[str, Any] | None = None,
    ) -> Completion:
        self.calls.append((list(messages), json_schema))
        text = self._responder(messages, model, json_schema)
        input_chars = sum(len(message["content"]) for message in messages)
        return Completion(text=text, input_tokens=input_chars // 4, output_tokens=len(text) // 4)
