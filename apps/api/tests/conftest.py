"""Runs the whole app with a fake provider that is slow enough to be caught in the act."""

from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from convosim_api.main import create_app
from convosim_api.settings import Settings
from fastapi import FastAPI


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    database = (tmp_path / "test.db").as_posix()
    return Settings(database_url=f"sqlite+aiosqlite:///{database}", fake_delay_s=0.02)


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def http(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """Answers a crash with a 500, as the real server does."""
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
        yield client
