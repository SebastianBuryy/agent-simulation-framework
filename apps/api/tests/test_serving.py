"""Starting and stopping the real server."""

import asyncio
import json
import socket
import sqlite3
from pathlib import Path

import httpx
import pytest
from convosim_api.main import build_server, serve
from convosim_api.settings import Settings
from convosim_api.store import migrate

START = {"template_id": "salary_negotiation", "provider": "fake", "runs_per_strategy": 25}


@pytest.fixture
def database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The database that `serve` will use, on a port that is free."""
    path = tmp_path / "test.db"
    monkeypatch.setenv("CONVOSIM_DATABASE_URL", f"sqlite+aiosqlite:///{path.as_posix()}")
    monkeypatch.setenv("CONVOSIM_PORT", "0")
    monkeypatch.setattr("sys.argv", ["convosim-web"])
    return path


async def test_the_server_stops_while_a_page_follows_a_simulation(settings: Settings) -> None:
    server = build_server(settings)
    listener = socket.create_server(("127.0.0.1", 0))
    url = f"http://127.0.0.1:{listener.getsockname()[1]}/api/simulations"
    serving = asyncio.create_task(server.serve(sockets=[listener]))
    async with httpx.AsyncClient(timeout=20) as page:
        simulation_id = (await page.post(url, json=START)).json()["id"]
        following = asyncio.create_task(page.get(f"{url}/{simulation_id}/events"))
        await asyncio.sleep(0.3)
        # This is what Ctrl+C does.
        server.should_exit = True
        await asyncio.wait_for(serving, 5)
        last = [line for line in (await following).text.splitlines() if line][-1]

    event = json.loads(last.removeprefix("data: "))
    assert (event["type"], event["simulation"]["status"]) == ("finished", "interrupted")


def test_a_second_start_leaves_the_running_simulation_alone(
    database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    migrate(f"sqlite+aiosqlite:///{database.as_posix()}")
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO simulations (id, template_id, title, provider, model, status, "
            "runs_per_strategy, scenario, created_at) "
            "VALUES ('a', 't', 'T', 'fake', 'fake', 'running', 1, '{}', '2026-01-01 00:00:00')"
        )
    with socket.create_server(("127.0.0.1", 0)) as first:
        port = first.getsockname()[1]
        monkeypatch.setenv("CONVOSIM_PORT", str(port))
        with pytest.raises(SystemExit) as refused:
            serve()

    assert f"Port {port} is not free" in str(refused.value.code)
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT status FROM simulations").fetchall() == [("running",)]


def test_a_database_from_a_newer_version_is_explained(database: Path) -> None:
    migrate(f"sqlite+aiosqlite:///{database.as_posix()}")
    with sqlite3.connect(database) as connection:
        connection.execute("UPDATE alembic_version SET version_num = '9999'")
    with pytest.raises(SystemExit) as refused:
        serve()
    assert "newer version" in str(refused.value.code)


def test_a_file_that_is_no_database_is_explained(database: Path) -> None:
    database.write_text("These are my notes. " * 50)
    with pytest.raises(SystemExit) as refused:
        serve()
    assert "file is not a database" in str(refused.value.code)
    assert database.read_text().startswith("These are my notes.")


def test_a_folder_that_does_not_exist_is_explained(
    tmp_path: Path, database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    missing = (tmp_path / "nowhere" / "test.db").as_posix()
    monkeypatch.setenv("CONVOSIM_DATABASE_URL", f"sqlite+aiosqlite:///{missing}")
    with pytest.raises(SystemExit) as refused:
        serve()
    assert missing in str(refused.value.code)


def test_the_help_names_the_command(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.argv", ["C:/python.exe C:/long/path/convosim-web", "--help"])
    with pytest.raises(SystemExit):
        serve()
    assert capsys.readouterr().out.startswith("usage: convosim-web [")
