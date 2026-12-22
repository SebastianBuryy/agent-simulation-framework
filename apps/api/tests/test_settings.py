from pathlib import Path

import pytest
from convosim_api.settings import LATEST_DESIGN, Settings


def test_the_latest_design_is_the_current_build() -> None:
    assert Settings().with_design(LATEST_DESIGN) == Settings()


@pytest.mark.parametrize("design", [1, 2])
def test_an_earlier_design_has_its_own_build(design: int) -> None:
    dist = Settings().with_design(design).web_dist
    assert dist == Settings().web_dist.parent / "designs" / str(design)


def test_no_choice_keeps_the_folder_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CONVOSIM_WEB_DIST", "elsewhere")
    assert Settings.from_env().with_design(None).web_dist == Path("elsewhere")
