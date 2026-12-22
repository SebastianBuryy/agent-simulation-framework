"""HTTP routes."""

import asyncio
import uuid
from collections.abc import AsyncIterator

from convosim.models import Run, Scenario
from convosim.providers.base import ProviderConfig, ProviderError
from convosim.providers.registry import load_provider_configs
from convosim.scenario_io import ScenarioError, resolve_parameters
from convosim.simulation import RUN_CAPS
from convosim.templates import list_templates, load_template
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from convosim_api import providers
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
from convosim_api.store import Store, now_utc
from convosim_api.tables import SimulationRow

_KEEP_ALIVE_S = 15.0
_BUSY = "Another simulation is still running. Stop it or wait for it to finish."

router = APIRouter(prefix="/api")


def _store(request: Request) -> Store:
    return request.app.state.store


def _runner(request: Request) -> Runner:
    return request.app.state.runner


@router.get("/templates")
async def get_templates() -> list[TemplateSummary]:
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
    return _template(template_id)


@router.get("/providers")
async def get_providers() -> list[ProviderInfo]:
    return await asyncio.gather(*map(providers.describe, _provider_configs().values()))


@router.get("/estimate")
async def get_estimate(template_id: str, provider: str, runs_per_strategy: int) -> Estimate:
    config = _provider_config(provider)
    return providers.estimate(_template(template_id), config, runs_per_strategy)


@router.post("/simulations", status_code=201)
async def start_simulation(body: StartSimulation, request: Request) -> SimulationDetail:
    template = _template(body.template_id)
    config = _provider_config(body.provider)
    cap = RUN_CAPS[config.kind]
    if body.runs_per_strategy > cap:
        raise HTTPException(422, f"{config.name} allows at most {cap} runs per strategy.")
    if body.max_cost_usd is not None and config.kind == "hosted" and not config.is_priced:
        raise HTTPException(422, f"Add token prices for {config.name} to use a spending cap.")
    try:
        scenario = resolve_parameters(template, body.parameters)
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
        template_id=template.id,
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
        await _store(request).add(row)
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
    return await _store(request).recent()


@router.get("/simulations/{simulation_id}")
async def get_simulation(simulation_id: str, request: Request) -> SimulationDetail:
    return await _simulation(request, simulation_id)


@router.get("/simulations/{simulation_id}/runs/{run_id}")
async def get_run(simulation_id: str, run_id: str, request: Request) -> Run:
    run = await _store(request).get_run(simulation_id, run_id)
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


async def _server_sent(events: AsyncIterator[StreamEvent]) -> AsyncIterator[str]:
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
        upcoming.cancel()


def _template(template_id: str) -> Scenario:
    try:
        return load_template(template_id)
    except ScenarioError as error:
        raise HTTPException(404, str(error)) from error


def _provider_configs() -> dict[str, ProviderConfig]:
    try:
        return load_provider_configs()
    except ProviderError as error:
        raise HTTPException(500, str(error)) from error


def _provider_config(name: str) -> ProviderConfig:
    config = _provider_configs().get(name)
    if config is None:
        raise HTTPException(422, f"There is no provider called '{name}'.")
    return config


async def _simulation(request: Request, simulation_id: str) -> SimulationDetail:
    detail = await _store(request).get(simulation_id)
    if detail is None:
        raise HTTPException(404, "This simulation does not exist.")
    return detail
