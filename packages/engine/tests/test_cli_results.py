"""Finished conversations must reach the user, whatever they contain and however the run ends."""

import asyncio
import json
import signal
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from convosim import cli, cli_output, stopping
from convosim.providers.base import ChatMessage, Completion, ProviderError
from convosim.providers.fake import FakeProvider, Responder, default_fake_responder
from convosim.scenario_io import scenario_to_yaml
from convosim.templates import load_template
from typer.testing import CliRunner

FAKE_RUN = ["run", "--template", "salary_negotiation", "--provider", "fake"]


def answering(objection: str) -> Responder:
    """A model for which every conversation raises the same objection."""

    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        text = default_fake_responder(messages, model, json_schema)
        if json_schema is None or "outcomes" not in json_schema["properties"]:
            return text
        return json.dumps({**json.loads(text), "objections": [objection]})

    return respond


class _Provider(FakeProvider):
    """Gives way to other tasks after each reply, as a real one does while it waits."""

    async def complete(self, *args: Any, **kwargs: Any) -> Completion:
        completion = await super().complete(*args, **kwargs)
        await asyncio.sleep(0)
        return completion


def install(monkeypatch: pytest.MonkeyPatch, responder: Responder) -> FakeProvider:
    provider = _Provider(responder)
    monkeypatch.setattr(cli, "create_provider", lambda config: provider)
    return provider


def test_brackets_in_model_text_are_shown(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    install(monkeypatch, answering("No [/b] today"))
    out = tmp_path / "report.json"

    result = CliRunner().invoke(cli.app, [*FAKE_RUN, "--runs", "2", "--out", str(out)])

    assert result.exit_code == 0, result.output
    assert "[/b]" in result.output
    assert len(json.loads(out.read_text(encoding="utf-8"))["runs"]) == 8


def test_brackets_in_scenario_text_are_shown(tmp_path: Path) -> None:
    template = load_template("salary_negotiation")
    first, *others = template.strategies
    odd = first.model_copy(update={"name": "[/b]Go"})
    path = tmp_path / "scenario.yaml"
    path.write_text(
        scenario_to_yaml(
            template.model_copy(update={"title": "Rise [/i]", "strategies": [odd, *others]})
        ),
        encoding="utf-8",
    )

    result = CliRunner().invoke(cli.app, ["run", str(path), "--provider", "fake", "--runs", "1"])

    assert result.exit_code == 0, result.output
    assert "[/b]Go" in result.output
    assert "Rise [/i]" in result.output


def test_text_the_terminal_has_no_characters_for_is_still_printed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install(monkeypatch, answering("Costs \u2265 budget"))

    # What Windows gives a program whose output goes to a file.
    result = CliRunner(charset="cp1252").invoke(cli.app, [*FAKE_RUN, "--runs", "2"])

    assert result.exit_code == 0, result.exception
    assert "Costs ?" in result.output


def test_an_unusable_output_path_is_reported_before_any_work(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    provider = install(monkeypatch, default_fake_responder)
    for out in (tmp_path / "missing" / "report.json", tmp_path):
        result = CliRunner().invoke(cli.app, [*FAKE_RUN, "--runs", "1", "--out", str(out)])

        assert result.exit_code == 2
        assert "cannot write to" in result.output
        assert provider.calls == []


def test_checking_the_output_path_changes_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def refuse(*_: object) -> str:
        raise ProviderError("down")

    install(monkeypatch, refuse)
    new, old = tmp_path / "new.json", tmp_path / "old.json"
    old.write_text("from last time", encoding="utf-8")
    for out in (new, old):
        result = CliRunner().invoke(cli.app, [*FAKE_RUN, "--runs", "1", "--out", str(out)])
        assert result.exit_code == 2

    assert not new.exists()
    assert old.read_text(encoding="utf-8") == "from last time"


def test_results_are_saved_even_if_showing_them_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def broken(*_: object) -> None:
        raise RuntimeError("cannot draw this")

    monkeypatch.setattr(cli_output, "render_report", broken)
    out = tmp_path / "report.json"

    result = CliRunner().invoke(cli.app, [*FAKE_RUN, "--runs", "1", "--out", str(out)])

    assert isinstance(result.exception, RuntimeError)
    assert len(json.loads(out.read_text(encoding="utf-8"))["runs"]) == 4


def interrupting(call: int) -> Responder:
    """A model during whose reply number `call` the user presses Ctrl+C."""
    calls = 0

    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        nonlocal calls
        calls += 1
        if calls == call:
            signal.raise_signal(signal.SIGINT)
        return default_fake_responder(messages, model, json_schema)

    return respond


def test_ctrl_c_keeps_the_finished_conversations(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    install(monkeypatch, interrupting(60))
    out = tmp_path / "report.json"

    result = CliRunner().invoke(cli.app, [*FAKE_RUN, "--runs", "10", "--out", str(out)])

    assert result.exit_code == 130
    runs = json.loads(out.read_text(encoding="utf-8"))["runs"]
    assert 0 < len(runs) < 40
    assert f"after {len(runs)} of 40 conversations" in result.output
    assert "simulated conversations" in result.output


def test_ctrl_c_before_anything_finished_reports_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    provider = install(monkeypatch, interrupting(1))
    out = tmp_path / "report.json"

    result = CliRunner().invoke(cli.app, [*FAKE_RUN, "--runs", "10", "--out", str(out)])

    assert result.exit_code == 130
    assert len(provider.calls) == 1
    assert not out.exists()


def test_a_draft_that_cannot_be_written_is_not_made(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    provider = install(monkeypatch, default_fake_responder)
    out = tmp_path / "missing" / "draft.yaml"

    result = CliRunner().invoke(cli.app, ["new", "A talk", "--provider", "fake", "--out", str(out)])

    assert result.exit_code == 2
    assert "cannot write to" in result.output
    assert provider.calls == []


def test_a_model_that_stops_answering_is_named_as_the_cause(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    def respond(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        nonlocal calls
        calls += 1
        if calls > 60:
            raise ProviderError("Cannot reach it [/b]")
        return default_fake_responder(messages, model, json_schema)

    install(monkeypatch, respond)
    monkeypatch.setattr(stopping, "_SILENCE_S", 0.0)

    result = CliRunner().invoke(cli.app, [*FAKE_RUN, "--runs", "10"])

    assert result.exit_code == 0, result.output
    assert "Stopped early, because no reply came" in result.output
    assert "Cannot reach it [/b]" in result.output
