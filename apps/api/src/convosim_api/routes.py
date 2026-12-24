"""HTTP routes."""

import asyncio
import uuid
from collections.abc import AsyncGenerator, AsyncIterator
from functools import lru_cache

from convosim.models import Run, Scenario
from convosim.providers.base import ProviderConfig, ProviderError
from convosim.scenario_io import ScenarioError, resolve_parameters
from convosim.simulation import RUN_CAPS
from convosim.templates import list_templates, load_template
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from convosim_api import providers
from convosim_api.lookup import (
    find_provider,
    find_scenario,
    find_template,
    get_store,
    provider_configs,
)
from convosim_api.runner import Runner
from convosim_api.schemas import (
    Estimate,
    PersonSummary,
    ProviderInfo,
    SimulationDetail,
    SimulationSummary,
    StartSimulation,
    StreamEvent,
    TemplateSummary,
)
from convosim_api.settings import Settings
from convosim_api.store import now_utc
from convosim_api.tables import SimulationRow

_KEEP_ALIVE_S = 15.0
_BUSY = "Another simulation is still running. Stop it or wait for it to finish."

router = APIRouter(prefix="/api")


def _runner(request: Request) -> Runner:
    return request.app.state.runner


@router.get("/templates")
async def get_templates() -> list[TemplateSummary]:
    return _summarise_templates()


@lru_cache
def _summarise_templates() -> list[TemplateSummary]:
    """Kept, because templates never change while the app runs and reading them takes 70 ms."""
    summaries: list[TemplateSummary] = []
    for info in list_templates():
        scenario = resolve_parameters(load_template(info.id), {})
        people = [PersonSummary(name=p.name, role=p.role) for p in scenario.participants()]
        summaries.append(
            TemplateSummary(
                id=info.id,
                title=info.title,
                situation=scenario.situation,
                protagonist=people[0],
                counterparts=people[1:],
                strategies=[strategy.name for strategy in scenario.strategies],
            )
        )
    return summaries


@router.get("/templates/{template_id}")
async def get_template(template_id: str) -> Scenario:
    """Returns the template with its `{{parameter}}` placeholders still in the text."""
    return find_template(template_id)


@router.get("/providers")
async def get_providers() -> list[ProviderInfo]:
    return await asyncio.gather(*map(providers.describe, provider_configs().values()))


def _check_runs(config: ProviderConfig, runs_per_strategy: int) -> None:
    cap = RUN_CAPS[config.kind]
    if not 1 <= runs_per_strategy <= cap:
        raise HTTPException(422, f"{config.name} allows 1 to {cap} runs per strategy.")


@router.get("/estimate")
async def get_estimate(
    request: Request,
    provider: str,
    runs_per_strategy: int,
    template_id: str | None = None,
    scenario_id: str | None = None,
) -> Estimate:
    config = find_provider(provider)
    _check_runs(config, runs_per_strategy)
    scenario = await find_scenario(request, template_id, scenario_id)
    return providers.estimate(scenario, config, runs_per_strategy)


@router.post("/simulations", status_code=201)
async def start_simulation(body: StartSimulation, request: Request) -> SimulationDetail:
    source = await find_scenario(request, body.template_id, body.scenario_id)
    config = find_provider(body.provider)
    _check_runs(config, body.runs_per_strategy)
    if body.max_cost_usd is not None and config.kind == "hosted" and not config.is_priced:
        raise HTTPException(422, f"Add token prices for {config.name} to use a spending cap.")
    try:
        scenario = resolve_parameters(source, body.parameters)
    except ScenarioError as error:
        raise HTTPException(422, str(error)) from error
    info = await providers.describe(config)
    if info.problem:
        raise HTTPException(409, info.problem)

    runner = _runner(request)
    if runner.is_busy:
        raise HTTPException(409, _BUSY)
    settings: Settings = request.app.state.settings
    row = SimulationRow(
        id=uuid.uuid4().hex[:12],
        template_id=body.template_id or f"own:{source.id}",
        scenario_id=body.scenario_id,
        title=scenario.title,
        provider=config.name,
        model=config.model,
        status="running",
        runs_per_strategy=body.runs_per_strategy,
        max_cost_usd=body.max_cost_usd,
        scenario=scenario.model_dump(mode="json"),
        created_at=now_utc(),
    )
    async with request.app.state.start_lock:
        if runner.is_busy:
            raise HTTPException(409, _BUSY)
        try:
            provider = providers.open_provider(config, fake_delay_s=settings.fake_delay_s)
        except ProviderError as error:
            raise HTTPException(409, str(error)) from error
        await get_store(request).add(row)
        runner.start(
            row.id,
            scenario,
            provider,
            runs_per_strategy=body.runs_per_strategy,
            max_cost_usd=body.max_cost_usd,
        )
    return await _simulation(request, row.id)


@router.get("/simulations")
async def get_simulations(request: Request) -> list[SimulationSummary]:
    return await get_store(request).recent()


@router.get("/simulations/{simulation_id}")
async def get_simulation(simulation_id: str, request: Request) -> SimulationDetail:
    return await _simulation(request, simulation_id)


@router.get("/simulations/{simulation_id}/runs/{run_id}")
async def get_run(simulation_id: str, run_id: str, request: Request) -> Run:
    run = await get_store(request).get_run(simulation_id, run_id)
    if run is None:
        raise HTTPException(404, "This conversation does not exist or has not finished yet.")
    return run


@router.post("/simulations/{simulation_id}/cancel")
async def cancel_simulation(simulation_id: str, request: Request) -> SimulationDetail:
    await _simulation(request, simulation_id)
    if not await _runner(request).cancel(simulation_id):
        raise HTTPException(409, "This simulation has already ended.")
    return await _simulation(request, simulation_id)


@router.get(
    "/simulations/{simulation_id}/events",
    response_class=StreamingResponse,
    responses={200: {"model": StreamEvent, "description": "A server-sent event per change."}},
)
async def get_events(simulation_id: str, request: Request) -> StreamingResponse:
    await _simulation(request, simulation_id)
    return StreamingResponse(
        _server_sent(_runner(request).events(simulation_id)),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )


async def _server_sent(events: AsyncGenerator[StreamEvent]) -> AsyncIterator[str]:
    """Formats events, with comments in quiet spells so that proxies keep the stream open."""
    upcoming = asyncio.ensure_future(anext(events, None))
    try:
        while True:
            done, _ = await asyncio.wait([upcoming], timeout=_KEEP_ALIVE_S)
            if not done:
                yield ": still here\n\n"
                continue
            event = upcoming.result()
            if event is None:
                return
            yield f"data: {event.model_dump_json()}\n\n"
            upcoming = asyncio.ensure_future(anext(events, None))
    finally:
        # Cancelling ends `events`, unless an event has just arrived. Then it has to be closed.
        if not upcoming.cancel():
            await events.aclose()


async def _simulation(request: Request, simulation_id: str) -> SimulationDetail:
    detail = await get_store(request).get(simulation_id)
    if detail is None:
        raise HTTPException(404, "This simulation does not exist.")
    return detail
