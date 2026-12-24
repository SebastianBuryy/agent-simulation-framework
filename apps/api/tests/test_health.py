"""Asking model servers whether they are ready."""

import ssl
from typing import Any

import httpx
import pytest
from convosim.providers.base import ProviderConfig
from convosim_api import providers


def server(base_url: str) -> ProviderConfig:
    return ProviderConfig(name="mine", kind="local", base_url=base_url, model="m")


@pytest.fixture
def certificates_loaded(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Counts how often certificates are loaded, which takes 0.4 seconds each time on Windows."""
    loaded: list[int] = []
    create = ssl.create_default_context

    def count(*args: Any, **kwargs: Any) -> ssl.SSLContext:
        loaded.append(1)
        return create(*args, **kwargs)

    monkeypatch.setattr(ssl, "create_default_context", count)
    return loaded


@pytest.fixture
def timeouts(monkeypatch: pytest.MonkeyPatch) -> list[httpx.Timeout]:
    """Answers every health check and notes how long it would have waited."""
    seen: list[httpx.Timeout] = []

    async def answer(client: httpx.AsyncClient, url: str) -> httpx.Response:
        seen.append(client.timeout)
        body = {"data": [{"id": "m"}]}
        return httpx.Response(200, json=body, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", answer)
    return seen


async def test_a_plain_address_needs_no_certificates(
    certificates_loaded: list[int], timeouts: list[httpx.Timeout]
) -> None:
    assert (await providers.describe(server("http://localhost:1/v1"))).ready
    assert certificates_loaded == []


async def test_a_secure_address_is_still_verified(
    certificates_loaded: list[int], timeouts: list[httpx.Timeout]
) -> None:
    assert (await providers.describe(server("https://models.example/v1"))).ready
    assert certificates_loaded


async def test_a_server_that_is_off_is_noticed_quickly(timeouts: list[httpx.Timeout]) -> None:
    """Windows takes two seconds to report that nothing listens on a port."""
    await providers.describe(server("http://localhost:1/v1"))
    assert timeouts[0].connect == 1.0
    assert timeouts[0].read == 2.0
