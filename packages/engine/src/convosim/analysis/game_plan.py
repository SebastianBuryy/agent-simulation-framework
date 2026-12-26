"""Turns finished conversations into what to say in the real one."""

from collections.abc import Iterable, Sequence

from convosim.analysis.advice import (
    Advice,
    Answer,
    as_example,
    best_strategy,
    needs_agreement,
)
from convosim.analysis.contrasts import Contrast, find_contrasts
from convosim.analysis.exchanges import Moment, spoken_turns, to_moment
from convosim.analysis.stats import NumericSummary, summarise_numeric
from convosim.models import Run, Scenario
from convosim.wording import telling_words

_MAX_OPENINGS = 2
# Below this rate, the best approach still fails more often than it works.
_ENOUGH = 0.5
# A text with a smaller share of new words than this says the same as the other one.
_ENOUGH_NEW = 0.5


class GamePlan(Advice):
    """What to do in the real conversation. `strategy` is None if nothing met the goal
    or ended in a compromise."""

    strategy: str | None
    needs_agreement: bool
    """Whether the goal is to get someone to agree, rather than to tell them something."""
    caution: str | None
    """Why to be careful with this plan, if there is a reason."""
    openings: list[Moment]
    contrasts: list[Contrast]
    targets: dict[str, NumericSummary]


def build_plan(
    scenario: Scenario, runs: Sequence[Run], advice: Advice | None = None
) -> GamePlan | None:
    """Adds what code can find to `advice`. Returns None when no run was scored."""
    scored = [run for run in runs if run.success is not None]
    if not scored:
        return None
    best = best_strategy(scored)
    wins = [run for run in scored if run.success]
    me = scenario.protagonist.name
    of_best = [run for run in scored if run.strategy == best]
    examples = [run for run in of_best if run.success] or [r for r in of_best if r.compromise]
    openings = [
        to_moment(run, turn)
        for run in sorted(examples, key=as_example)
        if (turn := next((t for t in spoken_turns(run) if t.speaker == me), None))
    ]
    advice = advice or Advice()
    return GamePlan(
        answers=_merged(advice.answers),
        request=advice.request,
        fallback=advice.fallback,
        strategy=best,
        needs_agreement=needs_agreement(scenario),
        caution=_caution(of_best),
        openings=_different(openings),
        contrasts=find_contrasts(scenario, scored),
        targets=_targets(scenario, wins),
    )


def _caution(of_best: Sequence[Run]) -> str | None:
    """Warns when even the best approach, which these conversations took, mostly missed the goal."""
    met = sum(run.success is True for run in of_best)
    settled = sum(run.compromise for run in of_best)
    if not of_best or met / len(of_best) >= _ENOUGH:
        return None
    if met == 0:
        result = (
            f"No conversation met the goal. With the best approach, {settled} of {len(of_best)} "
            "ended in a compromise you would accept, so prepare for that or try another approach."
        )
        return f"{result} Check too that what you ask for is within their reach."
    also = f" Another {settled} ended in a compromise you would accept." if settled else ""
    return (
        f"Even the best approach met the goal in only {met} of {len(of_best)} conversations, so "
        f"treat this as a starting point.{also} Try another approach, or check that what you ask "
        "for is within their reach."
    )


def _different(openings: Iterable[Moment]) -> list[Moment]:
    """The first few openings, without those that only reword an earlier one."""
    kept: list[Moment] = []
    for opening in openings:
        if not any(_repeats(opening.text, earlier.text) for earlier in kept):
            kept.append(opening)
    return kept[:_MAX_OPENINGS]


def _merged(answers: Iterable[Answer]) -> list[Answer]:
    """Puts objections together that get the same answer."""
    kept: list[Answer] = []
    for answer in answers:
        same = next((earlier for earlier in kept if _is_same_answer(answer, earlier)), None)
        if same is None:
            kept.append(answer.model_copy(deep=True))
        else:
            same.also.append(answer.concern)
            same.run_ids = list(dict.fromkeys([*same.run_ids, *answer.run_ids]))
    return kept


def _is_same_answer(answer: Answer, earlier: Answer) -> bool:
    if answer.exchange is None or earlier.exchange is None:
        return False
    return _repeats(answer.exchange.key, earlier.exchange.key)


def _repeats(text: str, earlier: str) -> bool:
    words = telling_words(text)
    return bool(words) and len(words - telling_words(earlier)) / len(words) < _ENOUGH_NEW


def _targets(scenario: Scenario, wins: Sequence[Run]) -> dict[str, NumericSummary]:
    targets: dict[str, NumericSummary] = {}
    for outcome in scenario.outcomes:
        if outcome.type != "number":
            continue
        values = [
            float(value)
            for run in wins
            if isinstance(value := run.outcome_values.get(outcome.name), int | float)
        ]
        if summary := summarise_numeric(values):
            targets[outcome.name] = summary
    return targets
