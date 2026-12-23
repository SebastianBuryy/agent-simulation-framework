"""Builds the FastAPI app and serves it together with the built web client."""

import argparse
import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from convosim_api.routes import router
from convosim_api.runner import Runner
from convosim_api.scenario_routes import router as scenario_router
from convosim_api.settings import LATEST_DESIGN, Settings
from convosim_api.store import Store, migrate

_HOST = "127.0.0.1"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        await asyncio.to_thread(migrate, settings.database_url)
        store = Store(settings.database_url)
        await store.mark_interrupted()
        app.state.settings = settings
        app.state.store = store
        app.state.runner = Runner(store)
        app.state.start_lock = asyncio.Lock()
        try:
            yield
        finally:
            await app.state.runner.close()
            await store.close()

    app = FastAPI(
        title="convosim",
        lifespan=lifespan,
        # Route names become the function names of the generated web client.
        generate_unique_id_function=lambda route: route.name,
    )
    # The app has no login, so only pages on this machine may talk to it.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    app.include_router(router)
    app.include_router(scenario_router)
    if settings.web_dist.is_dir():
        _serve_web(app, settings.web_dist.resolve())
    return app


def _serve_web(app: FastAPI, dist: Path) -> None:
    @app.get("/{path:path}", include_in_schema=False)
    async def web(path: str) -> FileResponse:  # pyright: ignore[reportUnusedFunction]
        """Serves a built file, or the app itself for paths its router handles."""
        if path.startswith("api/"):
            raise HTTPException(404)
        file = (dist / path).resolve()
        is_inside = file.is_relative_to(dist)
        return FileResponse(file if is_inside and file.is_file() else dist / "index.html")


def serve() -> None:
    parser = argparse.ArgumentParser(description="Starts the convosim web app.")
    parser.add_argument(
        "--design",
        type=int,
        choices=range(1, LATEST_DESIGN + 1),
        help=f"which design of the web app to show ({LATEST_DESIGN} is the latest)",
    )
    design: int | None = parser.parse_args().design
    settings = Settings.from_env().with_design(design)
    if not settings.web_dist.is_dir():
        script = "build" if design in (None, LATEST_DESIGN) else "build:designs"
        print(f"This web app is not built. Run `npm install` and `npm run {script}` in apps/web.")
    uvicorn.run(create_app(settings), host=_HOST, port=settings.port)
