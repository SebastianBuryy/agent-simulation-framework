"""Scenario templates bundled with the package."""

from importlib import resources

from pydantic import BaseModel

from convosim.models import Scenario
from convosim.scenario_io import ScenarioError, scenario_from_yaml

_SUFFIX = ".yaml"


class TemplateInfo(BaseModel):
    id: str
    title: str


def list_templates() -> list[TemplateInfo]:
    """Returns every bundled template, ordered by id."""
    infos = [
        TemplateInfo(id=scenario.id, title=scenario.title)
        for scenario in (_read(name) for name in _template_ids())
    ]
    return sorted(infos, key=lambda info: info.id)


def load_template(template_id: str) -> Scenario:
    """Loads a bundled template. Raises `ScenarioError` for an unknown id."""
    ids = _template_ids()
    if template_id not in ids:
        raise ScenarioError(
            f"unknown template '{template_id}'. Available: {', '.join(sorted(ids))}"
        )
    return _read(template_id)


def _template_ids() -> list[str]:
    return [
        entry.name.removesuffix(_SUFFIX)
        for entry in resources.files(__package__).iterdir()
        if entry.name.endswith(_SUFFIX)
    ]


def _read(template_id: str) -> Scenario:
    text = resources.files(__package__).joinpath(template_id + _SUFFIX).read_text("utf-8")
    return scenario_from_yaml(text)
