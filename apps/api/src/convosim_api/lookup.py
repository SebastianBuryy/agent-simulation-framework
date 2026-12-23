"""Finds what a request refers to, or answers with an error the user can act on."""

from convosim.models import Scenario
from convosim.providers.base import ProviderConfig, ProviderError
from convosim.providers.registry import load_provider_configs
from convosim.scenario_io import ScenarioError
from convosim.templates import load_template
from fastapi import HTTPException, Request

from convosim_api.schemas import SavedScenario
from convosim_api.store import Store


def get_store(request: Request) -> Store:
    return request.app.state.store


def find_template(template_id: str) -> Scenario:
    try:
        return load_template(template_id)
    except ScenarioError as error:
        raise HTTPException(404, str(error)) from error


async def find_saved(request: Request, scenario_id: str) -> SavedScenario:
    saved = await get_store(request).get_scenario(scenario_id)
    if saved is None:
        raise HTTPException(404, "This scenario does not exist. It may have been deleted.")
    return saved


async def find_scenario(
    request: Request, template_id: str | None, scenario_id: str | None
) -> Scenario:
    """The template or the user's own scenario, whichever of the two is named."""
    if scenario_id is not None and template_id is None:
        return (await find_saved(request, scenario_id)).scenario
    if template_id is not None and scenario_id is None:
        return find_template(template_id)
    raise HTTPException(422, "Name either a template or a scenario of your own.")


def provider_configs() -> dict[str, ProviderConfig]:
    try:
        return load_provider_configs()
    except ProviderError as error:
        raise HTTPException(500, str(error)) from error


def find_provider(name: str) -> ProviderConfig:
    config = provider_configs().get(name)
    if config is None:
        raise HTTPException(422, f"There is no provider called '{name}'.")
    return config
