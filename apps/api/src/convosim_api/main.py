"""Builds the FastAPI app and serves it together with the built web client."""

import argparse
import asyncio
import os
import socket
import sys
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from convosim_api.routes import router
from convosim_api.runner import Runner
from convosim_api.scenario_routes import router as scenario_router
from convosim_api.settings import LATEST_DESIGN, Settings
from convosim_api.store import DatabaseUnusable, Store, migrate

_HOST = "127.0.0.1"
_SHUTDOWN_S = 5

_CACHE_FOR_EVER = {"Cache-Control": "public, max-age=31536000, immutable"}
_ASK_EACH_TIME = {"Cache-Control": "no-cache"}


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
    app.exception_handler(RequestValidationError)(_refuse_input)
    app.include_router(router)
    app.include_router(scenario_router)
    if settings.web_dist.is_dir():
        _serve_web(app, settings.web_dist.resolve())
    return app


async def _refuse_input(_: Request, error: RequestValidationError) -> JSONResponse:
    """Says what is wrong without repeating the input, which can be huge or impossible to send."""
    problems = [{key: problem[key] for key in ("type", "loc", "msg")} for problem in error.errors()]
    return JSONResponse({"detail": problems}, status_code=422)


def _serve_web(app: FastAPI, dist: Path) -> None:
    @app.get("/{path:path}", include_in_schema=False)
    def web(path: str) -> FileResponse:  # pyright: ignore[reportUnusedFunction]
        """Serves a built file, or the app itself for paths its router handles."""
        if path.startswith("api/"):
            raise HTTPException(404)
        # The name alone decides, before anything looks at the file. The name can be a network
        # path, and Windows logs in to its server as soon as a program looks at one.
        file = Path(os.path.abspath(dist / path))
        found = file.is_relative_to(dist) and file.is_file()
        # Files in this folder have a hash in their name, so their content never changes.
        if file.is_relative_to(dist / "assets"):
            if not found:
                raise HTTPException(404)
            return FileResponse(file, headers=_CACHE_FOR_EVER)
        return FileResponse(file if found else dist / "index.html", headers=_ASK_EACH_TIME)


def serve() -> None:
    parser = argparse.ArgumentParser(
        prog="convosim-web", description="Starts the convosim web app."
    )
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
    # The port comes first. A second start must not touch the database that the first one uses.
    listener = _listen(settings.port)
    try:
        migrate(settings.database_url)
    except DatabaseUnusable as error:
        sys.exit(str(error))
    # The server raises Ctrl+C again once it has shut down.
    with suppress(KeyboardInterrupt):
        build_server(settings).run(sockets=[listener])


def _listen(port: int) -> socket.socket:
    try:
        return socket.create_server((_HOST, port))
    except OSError:
        sys.exit(
            f"Port {port} is not free. If the app is already running, open http://{_HOST}:{port}. "
            "To start it on another port, set CONVOSIM_PORT."
        )


class _Server(uvicorn.Server):
    """Ends the simulation first when it stops, because pages stay connected until it has ended."""

    def __init__(self, app: FastAPI, port: int) -> None:
        # The limit is for requests that wait for a model, such as a draft.
        limit = _SHUTDOWN_S
        super().__init__(uvicorn.Config(app, _HOST, port, timeout_graceful_shutdown=limit))
        self._app = app

    async def shutdown(self, sockets: list[socket.socket] | None = None) -> None:
        await self._app.state.runner.close()
        await super().shutdown(sockets)


def build_server(settings: Settings) -> uvicorn.Server:
    return _Server(create_app(settings), settings.port)
