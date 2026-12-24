import json
from collections.abc import Sequence

import pytest
from convosim.analysis.themes import MAX_THEMES, group_objections, max_calls
from convosim.models import Run, RunAnalysis
from convosim.providers.base import ChatMessage
from convosim.providers.fake import FakeProvider


def run_with(run_id: str, strategy: str, *objections: str) -> Run:
    analysis = RunAnalysis(turning_point=None, objections=list(objections))
    return Run(id=run_id, strategy=strategy, seed=0, status="completed", analysis=analysis)


RUNS = [
    run_with("a-000", "A", "Too expensive", "Bad timing"),
    run_with("a-001", "A", "The price is high"),
    run_with("b-000", "B", "The price is high", "Too expensive"),
]


def answer(*themes: tuple[str, list[int]]) -> str:
    return json.dumps({"themes": [{"label": label, "items": items} for label, items in themes]})


async def test_counts_each_run_once_per_theme() -> None:
    provider = FakeProvider(lambda *_: answer(("Price", [0, 2]), ("Timing", [1])))

    themes = await group_objections(RUNS, provider)

    assert [(t.label, t.run_ids) for t in themes] == [
        ("Price", ["a-000", "a-001", "b-000"]),
        ("Timing", ["a-000"]),
    ]


async def test_objections_left_out_by_the_model_keep_their_own_words() -> None:
    provider = FakeProvider(lambda *_: answer(("Price", [0, 2, 2, 99])))

    themes = await group_objections(RUNS, provider)

    assert [t.label for t in themes] == ["Price", "Bad timing"]


async def test_an_objection_belongs_to_one_theme_only() -> None:
    provider = FakeProvider(lambda *_: answer(("Price", [0, 2]), ("Money", [0]), ("Timing", [1])))

    themes = await group_objections(RUNS, provider)

    assert [t.label for t in themes] == ["Price", "Timing"]


async def test_a_single_objection_needs_no_model() -> None:
    provider = FakeProvider(lambda *_: pytest.fail("called the model"))

    themes = await group_objections([RUNS[1]], provider)

    assert [(t.label, t.run_ids) for t in themes] == [("The price is high", ["a-001"])]


async def test_invalid_replies_are_repaired_then_fall_back_to_the_raw_wording() -> None:
    calls: list[int] = []

    def nonsense(*_: object) -> str:
        calls.append(1)
        return "not json"

    themes = await group_objections(RUNS, FakeProvider(nonsense))

    assert len(calls) == 3
    assert {t.label for t in themes} == {"Too expensive", "Bad timing", "The price is high"}


async def test_only_the_most_common_themes_are_kept() -> None:
    many = [run_with(f"a-{n:03d}", "A", f"Reason {n}") for n in range(20)]
    provider = FakeProvider(lambda *_: answer())

    assert len(await group_objections(many, provider)) == MAX_THEMES


CONCERNS = ("Price", "Timing", "Fairness")


def many_runs() -> list[Run]:
    """100 conversations for each of 4 approaches. Each raises 2 concerns, always in new words."""
    return [
        run_with(
            f"{approach}-{n:03d}",
            approach,
            *(f"{CONCERNS[(n + k) % 3]} came up in {approach} {n}" for k in range(2)),
        )
        for approach in "ABCD"
        for n in range(100)
    ]


def listed(messages: Sequence[ChatMessage]) -> list[str]:
    return [line.partition(". ")[2] for line in messages[-1]["content"].splitlines()]


def sort_by_first_word(messages: Sequence[ChatMessage], *_: object) -> str:
    """Stands in for a model that sorts well, but never labels a theme the same way twice."""
    texts = listed(messages)
    return answer(
        *(
            (f"{concern}, {texts[0].lower()}", [i for i, t in enumerate(texts) if concern in t])
            for concern in CONCERNS
        )
    )


async def test_every_objection_is_counted_however_many_there_are() -> None:
    runs = many_runs()

    themes = await group_objections(runs, FakeProvider(sort_by_first_word))

    assert len(themes) == 3
    for concern in CONCERNS:
        (theme,) = (t for t in themes if t.label.startswith(concern))
        raised_in = [
            r.id for r in runs if r.analysis and any(concern in o for o in r.analysis.objections)
        ]
        assert theme.run_ids == raised_in


async def test_the_model_never_reads_too_many_objections_at_once() -> None:
    provider = FakeProvider(sort_by_first_word)

    await group_objections(many_runs(), provider)

    assert max(len(listed(messages)) for messages, _ in provider.calls) <= 150
    assert len(provider.calls) <= max_calls(400)


async def test_each_batch_holds_objections_from_every_approach() -> None:
    provider = FakeProvider(sort_by_first_word)

    await group_objections(many_runs(), provider)

    # Otherwise a theme that the merge missed would look like it belongs to one approach.
    first_batch = listed(provider.calls[0][0])
    assert {text.split()[-2] for text in first_batch} == set("ABCD")


async def test_batches_that_cannot_be_merged_still_count() -> None:
    def respond(messages: Sequence[ChatMessage], *_: object) -> str:
        texts = listed(messages)
        if not all("came up" in text for text in texts):
            return "not json"
        return answer(*((c.upper(), [i for i, t in enumerate(texts) if c in t]) for c in CONCERNS))

    themes = await group_objections(many_runs(), FakeProvider(respond))

    counts = {theme.label: len(theme.run_ids) for theme in themes}
    assert counts == {"PRICE": 268, "TIMING": 268, "FAIRNESS": 264}


async def test_two_themes_with_one_label_are_one_theme() -> None:
    provider = FakeProvider(lambda *_: answer(("Price", [0]), ("Timing", [1]), ("price ", [2])))

    themes = await group_objections(RUNS, provider)

    assert [(t.label, t.run_ids) for t in themes] == [
        ("Price", ["a-000", "a-001", "b-000"]),
        ("Timing", ["a-000"]),
    ]


@pytest.mark.parametrize(("runs", "calls"), [(1, 3), (50, 3), (51, 9), (400, 27)])
def test_the_number_of_calls_has_a_bound(runs: int, calls: int) -> None:
    assert max_calls(runs) == calls
