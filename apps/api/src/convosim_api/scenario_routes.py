"""HTTP routes for the scenarios a user makes."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from convosim.builder import Account, DraftFailed, draft_scenario, find_questions
from convosim.models import Scenario
from convosim.providers.base import Provider, ProviderError
from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError
from pydantic_core import PydanticSerializationError

from convosim_api import providers
from convosim_api.lookup import find_provider, find_saved, get_store
from convosim_api.schemas import (
    AskAboutScenario,
    DescribeScenario,
    SavedScenario,
    SaveScenario,
    ScenarioSummary,
)
from convosim_api.settings import Settings

router = APIRouter(prefix="/api/scenarios")


@router.post("/questions")
async def ask_questions(body: AskAboutScenario, request: Request) -> list[str]:
    """Asks for what a description leaves out. There may be nothing to ask."""
    async with _opened(body.provider, request) as provider:
        questions, _ = await find_questions(body.description, provider)
    return questions


@router.post("", status_code=201)
async def create_scenario(body: DescribeScenario, request: Request) -> SavedScenario:
    """Drafts a scenario from a description and saves it."""
    async with _opened(body.provider, request) as provider:
        draft = await draft_scenario(body.description, provider, answers=body.answers)
    told = Account(body.description, body.answers).told
    return await get_store(request).add_scenario(told, draft.scenario)


@asynccontextmanager
async def _opened(name: str, request: Request) -> AsyncGenerator[Provider]:
    """Opens a provider, and answers with what went wrong when it cannot be used."""
    settings: Settings = request.app.state.settings
    try:
        provider = providers.open_provider(find_provider(name), fake_delay_s=settings.fake_delay_s)
        try:
            yield provider
        finally:
            await provider.aclose()
    except ProviderError as error:
        raise HTTPException(409, str(error)) from error
    except DraftFailed as error:
        raise HTTPException(
            502, "The model could not turn that into a scenario. Try again, or add some detail."
        ) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.get("")
async def get_scenarios(request: Request) -> list[ScenarioSummary]:
    return await get_store(request).scenarios()


@router.get("/{scenario_id}")
async def get_scenario(scenario_id: str, request: Request) -> SavedScenario:
    return await find_saved(request, scenario_id)


@router.put("/{scenario_id}")
async def save_scenario(scenario_id: str, body: SaveScenario, request: Request) -> SavedScenario:
    await find_saved(request, scenario_id)
    try:
        scenario = Scenario.model_validate(body.scenario)
    except ValidationError as error:
        problem = error.errors()[0]["msg"].removeprefix("Value error, ")
        raise HTTPException(422, f"Not saved: {problem}.") from error
    try:
        # Half an emoji is a valid string that cannot be sent. Once saved, it broke the whole list.
        scenario.model_dump_json()
    except PydanticSerializationError as error:
        raise HTTPException(422, "Not saved: the text contains a broken character.") from error
    await get_store(request).update_scenario(scenario_id, scenario)
    return await find_saved(request, scenario_id)


@router.delete("/{scenario_id}", status_code=204)
async def delete_scenario(scenario_id: str, request: Request) -> None:
    """Deletes the scenario. Its simulations keep their own copy and stay."""
    await find_saved(request, scenario_id)
    await get_store(request).delete_scenario(scenario_id)
