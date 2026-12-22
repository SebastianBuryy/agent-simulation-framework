import json

import pytest
from convosim.analysis.themes import MAX_THEMES, group_objections
from convosim.models import Run, RunAnalysis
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
