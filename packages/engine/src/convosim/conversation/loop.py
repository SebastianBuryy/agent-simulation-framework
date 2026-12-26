"""The turn loop that plays one simulated conversation."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from convosim.asking import ask_for
from convosim.conversation.belief import Belief, Move, Reading
from convosim.conversation.character import describe_character, pick_moods, pick_traits
from convosim.conversation.cleaning import clean_reply
from convosim.conversation.prompts import (
    SYSTEM_SPEAKER,
    build_participant_messages,
    join_note,
)
from convosim.conversation.resistance import reading_messages, with_decision
from convosim.conversation.speaker import SpeakerState, next_speaker
from convosim.models.run import Turn, Usage
from convosim.models.scenario import Persona, Scenario, Strategy
from convosim.providers.base import ChatMessage, Provider, ProviderError

# The middle of the scale from 1 to 5.
_ORDINARY = 3
# In the last three messages, whoever speaks may not get another turn.
_LAST_CHANCE_TURNS = 3
_MAX_COUNTERPART_STREAK = 2


@dataclass
class ConversationResult:
    turns: list[Turn]
    usage: Usage
    ended_naturally: bool


async def run_conversation(
    scenario: Scenario,
    strategy: Strategy,
    provider: Provider,
    *,
    seed: int,
    temperature: float = 0.8,
    on_turn: Callable[[Turn], Awaitable[None]] | None = None,
) -> ConversationResult:
    """Plays one conversation until it ends or `scenario.limits.max_turns` calls are made.

    Each model call counts toward the bound, including calls that yield an empty
    reply, so a misbehaving model cannot stall the loop.
    """
    return await _Conversation(scenario, strategy, provider, seed, temperature, on_turn).run()


class _Conversation:
    def __init__(
        self,
        scenario: Scenario,
        strategy: Strategy,
        provider: Provider,
        seed: int,
        temperature: float,
        on_turn: Callable[[Turn], Awaitable[None]] | None,
    ) -> None:
        self._scenario = scenario
        self._strategy = strategy
        self._provider = provider
        self._temperature = temperature
        self._on_turn = on_turn
        self._moods = pick_moods(scenario, seed)
        self._traits = pick_traits(scenario, seed)
        self._active = [c for c in scenario.counterparts if c.joins_at_turn == 0]
        self._speaker_state = SpeakerState()
        self._turns: list[Turn] = []
        self._usage = Usage()
        self._beliefs = {
            c.name: self._first_belief(c) for c in scenario.counterparts if c.reason.strip()
        }
        self._last_speaker: str | None = None
        self._last_text = ""
        self._closing: set[str] = set()
        self._counterpart_streak = 0

    async def run(self) -> ConversationResult:
        for turns_left in range(self._scenario.limits.max_turns, 0, -1):
            persona = self._persona(await self._pick_speaker(is_last=turns_left == 1))
            wants_to_end = await self._take_turn(persona, turns_left)
            if self._is_over(persona.name, wants_to_end):
                return self._result(ended_naturally=True)
        return self._result(ended_naturally=False)

    def _is_over(self, speaker: str, wants_to_end: bool) -> bool:
        """Whether two people want to end, or one person has said so twice running.

        A single end marker is not enough, because small models add it to messages that
        still expect an answer.
        """
        if not wants_to_end:
            self._closing.discard(speaker)
            return False
        if self._closing:
            return True
        self._closing.add(speaker)
        return False

    def _result(self, *, ended_naturally: bool) -> ConversationResult:
        return ConversationResult(self._turns, self._usage, ended_naturally)

    @property
    def _spoken(self) -> int:
        return sum(1 for turn in self._turns if turn.speaker != SYSTEM_SPEAKER)

    async def _pick_speaker(self, *, is_last: bool) -> str:
        joiner = None if is_last else await self._admit_joiner()
        if joiner is not None:
            return joiner.name
        protagonist = self._scenario.protagonist.name
        # Counterparts often name each other, so without a cap they talk past the protagonist.
        if self._counterpart_streak >= (1 if is_last else _MAX_COUNTERPART_STREAK):
            return protagonist
        return next_speaker(
            self._speaker_state,
            protagonist=protagonist,
            active_counterparts=[c.name for c in self._active],
            last_speaker=self._last_speaker,
            last_text=self._last_text,
        )

    async def _admit_joiner(self) -> Persona | None:
        spoken = self._spoken
        if spoken == 0:
            return None
        joiners = [
            c
            for c in self._scenario.counterparts
            if c.joins_at_turn == spoken and c not in self._active
        ]
        if not joiners:
            return None
        self._active.extend(joiners)
        for joiner in joiners:
            await self._add(Turn(index=spoken, speaker=SYSTEM_SPEAKER, text=join_note(joiner)))
        return joiners[0]

    def _persona(self, name: str) -> Persona:
        return next(p for p in self._scenario.participants() if p.name == name)

    async def _take_turn(self, persona: Persona, turns_left: int) -> bool:
        """Requests one reply and returns whether it carried the end marker."""
        is_protagonist = persona.name == self._scenario.protagonist.name
        belief = self._beliefs.get(persona.name)
        messages = build_participant_messages(
            self._scenario,
            persona,
            strategy=self._strategy if is_protagonist else None,
            mood=self._moods.get(persona.name),
            character=describe_character(self._traits.get(persona.name, {})),
            transcript=self._turns,
            # Someone with a belief is told when to settle it, see `_decide`.
            turns_left=None if belief else turns_left,
            is_agreed=bool(self._beliefs) and all(b.has_agreed for b in self._beliefs.values()),
        )
        move = await self._decide(persona, belief, turns_left) if belief else None
        if belief and move:
            messages = with_decision(messages, persona, belief, move)
        reply = clean_reply(
            await self._ask(persona, messages),
            speaker=persona.name,
            participants=[p.name for p in self._scenario.participants()],
        )
        self._last_speaker = persona.name
        self._counterpart_streak = 0 if is_protagonist else self._counterpart_streak + 1
        if reply.text:
            await self._record(persona.name, reply.text)
        # Decided in code, because small models forget the end marker or overuse it.
        if move and move != "keep_to_it":
            return move == "leave"
        return reply.ended

    def _first_belief(self, persona: Persona) -> Belief:
        levels = self._traits.get(persona.name, {})
        return Belief(
            openness=levels.get("openness", _ORDINARY),
            patience=levels.get("patience", _ORDINARY),
            has_worry=bool(persona.worry.strip()),
        )

    async def _decide(self, persona: Persona, belief: Belief, turns_left: int) -> Move:
        """Reads what was said since `persona` last spoke and lets it count."""
        if belief.has_agreed:
            return belief.take(None)
        spoken = [turn for turn in self._turns if turn.speaker != SYSTEM_SPEAKER]
        reading, usage = await ask_for(
            self._provider, reading_messages(persona, spoken), Reading, model=persona.model
        )
        self._usage += usage
        if reading is None:
            raise ProviderError(f"no usable reading of a message to {persona.name}")
        return belief.take(reading, is_last_chance=turns_left <= _LAST_CHANCE_TURNS)

    async def _ask(self, persona: Persona, messages: list[ChatMessage]) -> str:
        """The raw next message of `persona`."""
        completion = await self._provider.complete(
            messages, model=persona.model, temperature=self._temperature
        )
        self._usage += Usage(
            calls=1, input_tokens=completion.input_tokens, output_tokens=completion.output_tokens
        )
        return completion.text

    async def _add(self, turn: Turn) -> None:
        self._turns.append(turn)
        if self._on_turn:
            await self._on_turn(turn)

    async def _record(self, speaker: str, text: str) -> None:
        turn = Turn(index=self._spoken, speaker=speaker, text=text)
        self._last_text = text
        await self._add(turn)
