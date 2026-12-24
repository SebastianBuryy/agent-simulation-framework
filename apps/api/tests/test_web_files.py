"""Serving the built web app."""

from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from convosim_api.main import create_app
from convosim_api.settings import Settings


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("the page")
    (dist / "icon.svg").write_text("<svg/>")
    (dist / "assets" / "index-abc123.js").write_text("the script")
    (tmp_path / "secret.txt").write_text("secret")
    return dist


@pytest.fixture
async def web(dist: Path) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(Settings(web_dist=dist))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
        yield client


@pytest.mark.parametrize("path", ["/", "/simulations/abc", "/scenarios/abc?from=home"])
async def test_the_routes_of_the_web_app_get_the_page(web: httpx.AsyncClient, path: str) -> None:
    response = await web.get(path)
    assert (response.status_code, response.text) == (200, "the page")


@pytest.mark.parametrize(
    "path", ["/..%2Fsecret.txt", "/assets/..%2F..%2Fsecret.txt", "/..%5Csecret.txt", "/%00"]
)
async def test_files_outside_the_web_folder_are_not_served(
    web: httpx.AsyncClient, path: str
) -> None:
    assert (await web.get(path)).text == "the page"


@pytest.mark.parametrize(
    "path", ["///server/share/x.png", "/%5C%5Cserver%5Cshare%5Cx.png", "/C:%5Cx.png"]
)
async def test_a_path_to_another_machine_is_never_looked_at(
    web: httpx.AsyncClient, dist: Path, path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Windows logs in to the server of a network path when a program looks at one."""
    looked_at: list[Path] = []

    def look(self: Path) -> bool:
        looked_at.append(self)
        return False

    monkeypatch.setattr(Path, "resolve", lambda self: look(self) or self)
    monkeypatch.setattr(Path, "is_file", look)
    response = await web.get(f"http://localhost{path}")

    assert response.text == "the page"
    assert [file for file in looked_at if dist not in file.parents] == []


async def test_only_files_with_a_hash_in_their_name_are_cached(web: httpx.AsyncClient) -> None:
    script = await web.get("/assets/index-abc123.js")
    assert script.text == "the script"
    assert "immutable" in script.headers["cache-control"]
    for path in ("/", "/simulations/abc", "/icon.svg"):
        assert (await web.get(path)).headers["cache-control"] == "no-cache"


async def test_a_script_of_an_older_build_is_missing_rather_than_the_page(
    web: httpx.AsyncClient,
) -> None:
    response = await web.get("/assets/index-old999.js")
    assert response.status_code == 404
    assert "cache-control" not in response.headers
