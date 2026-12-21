import asyncio
import json
from collections.abc import Coroutine, Sequence
from pathlib import Path
from typing import Any

import pytest
from convosim import cli
from convosim.analysis.report import Report, StrategyReport
from convosim.analysis.stats import NumericSummary
from convosim.cli_render import render_report, render_usage
from convosim.models import Usage
from convosim.providers.base import ChatMessage, Completion, ProviderConfig, ProviderError
from rich.console import Console
from typer.testing import CliRunner

runner = CliRunner()
FAKE_RUN = ["run", "--template", "salary_negotiation", "--provider", "fake"]


def test_run_template_with_fake() -> None:
    result = runner.invoke(cli.app, [*FAKE_RUN, "--runs", "2"])
    assert result.exit_code == 0, result.output
    for strategy in ("Impact first", "Competing", "Market data", "Promotion path"):
        assert strategy.split()[0] in result.output
    assert "simulated conversations" in result.output.lower()
    assert "calls" in result.output


def test_run_writes_json(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    result = runner.invoke(cli.app, [*FAKE_RUN, "--runs", "2", "--out", str(out)])
    assert result.exit_code == 0, result.output
    data = json.loads(out.read_text(encoding="utf-8"))
    assert len(data["report"]["strategies"]) == 4
    assert len(data["runs"]) == 8


def test_run_from_scenario_path(tmp_path: Path) -> None:
    from convosim.scenario_io import scenario_to_yaml
    from convosim.templates import load_template

    path = tmp_path / "scenario.yaml"
    path.write_text(scenario_to_yaml(load_template("salary_negotiation")), encoding="utf-8")
    result = runner.invoke(cli.app, ["run", str(path), "--provider", "fake", "--runs", "1"])
    assert result.exit_code == 0, result.output


def test_valid_param_is_applied(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    args = [*FAKE_RUN, "--runs", "1", "--param", "current_salary=82,000", "--out", str(out)]
    result = runner.invoke(cli.app, args)
    assert result.exit_code == 0, result.output


def test_bad_param_exit_2() -> None:
    result = runner.invoke(cli.app, [*FAKE_RUN, "--param", "current_salary=70k"])
    assert result.exit_code == 2
    assert "current_salary" in result.output
    assert "number" in result.output
    assert "Traceback" not in result.output


def test_unknown_param_exit_2() -> None:
    result = runner.invoke(cli.app, [*FAKE_RUN, "--param", "bogus=1"])
    assert result.exit_code == 2
    assert "bogus" in result.output
    assert "Traceback" not in result.output


def test_bracketed_error_text_is_not_parsed_as_markup() -> None:
    result = runner.invoke(cli.app, [*FAKE_RUN, "--param", "[/x]=1"])
    assert result.exit_code == 2
    assert "[/x]" in result.output
    assert "Traceback" not in result.output


def test_run_uses_a_single_event_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    real_run = asyncio.run

    def counting_run(coro: Coroutine[Any, Any, Any]) -> Any:
        calls.append(1)
        return real_run(coro)

    monkeypatch.setattr(cli.asyncio, "run", counting_run)
    result = runner.invoke(cli.app, [*FAKE_RUN, "--runs", "1"])
    assert result.exit_code == 0, result.output
    assert len(calls) == 1


def test_malformed_param_exit_2() -> None:
    result = runner.invoke(cli.app, [*FAKE_RUN, "--param", "no_equals_sign"])
    assert result.exit_code == 2
    assert "key=value" in result.output


def test_runs_over_cap_exit_2() -> None:
    result = runner.invoke(cli.app, [*FAKE_RUN, "--runs", "26"])
    assert result.exit_code == 2
    assert "25" in result.output
    assert "Traceback" not in result.output


class _UnreachableProvider:
    def __init__(self, config: ProviderConfig) -> None:
        self.config = config

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        temperature: float = 0.8,
        json_schema: dict[str, Any] | None = None,
    ) -> Completion:
        raise ProviderError("Cannot reach provider 'ollama' at localhost. Is Ollama running?")


def test_unreachable_ollama_exit_2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "create_provider", _UnreachableProvider)
    result = runner.invoke(cli.app, ["run", "--template", "salary_negotiation"])
    assert result.exit_code == 2
    assert "Is Ollama running" in result.output
    assert "Traceback" not in result.output


def test_requires_exactly_one_source(tmp_path: Path) -> None:
    neither = runner.invoke(cli.app, ["run", "--provider", "fake"])
    both = runner.invoke(
        cli.app, ["run", str(tmp_path / "x.yaml"), "--template", "salary_negotiation"]
    )
    assert neither.exit_code == 2
    assert both.exit_code == 2


def test_missing_scenario_file_exit_2(tmp_path: Path) -> None:
    result = runner.invoke(cli.app, ["run", str(tmp_path / "gone.yaml"), "--provider", "fake"])
    assert result.exit_code == 2
    assert "Traceback" not in result.output


def test_unknown_provider_exit_2() -> None:
    result = runner.invoke(cli.app, ["run", "--template", "salary_negotiation", "--provider", "x"])
    assert result.exit_code == 2
    assert "x" in result.output


def test_templates_list_and_show() -> None:
    listing = runner.invoke(cli.app, ["templates", "list"])
    assert listing.exit_code == 0
    assert "salary_negotiation" in listing.output
    shown = runner.invoke(cli.app, ["templates", "show", "salary_negotiation"])
    assert shown.exit_code == 0
    assert "strategies:" in shown.output
    missing = runner.invoke(cli.app, ["templates", "show", "nope"])
    assert missing.exit_code == 2


def test_providers_list() -> None:
    result = runner.invoke(cli.app, ["providers", "list"])
    assert result.exit_code == 0
    for name in ("ollama", "groq", "openrouter", "fake"):
        assert name in result.output


def test_providers_check_fake() -> None:
    result = runner.invoke(cli.app, ["providers", "check", "fake"])
    assert result.exit_code == 0
    assert "ok" in result.output.lower()


def test_providers_check_failure_exit_2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "create_provider", _UnreachableProvider)
    result = runner.invoke(cli.app, ["providers", "check", "ollama"])
    assert result.exit_code == 2
    assert "Is Ollama running" in result.output


def _strategy_report(rate: float | None, objection: str | None) -> StrategyReport:
    return StrategyReport(
        strategy="Soft ask",
        runs_total=10,
        runs_scored=9,
        successes=7,
        success_rate=rate,
        interval=(0.4, 0.89),
        numeric={
            "salary": NumericSummary(
                n=9, median=88000.0, q1=1.0, q3=2.0, min=1.0, max=2.0, values=[1.0]
            )
        },
        categorical={},
        top_objections=[(objection, 3)] if objection else [],
        failure_points=[],
        status_counts={},
    )


def _render_text(report: Report) -> str:
    console = Console(width=120, record=True, force_terminal=False)
    console.print(render_report(report))
    return console.export_text()


def test_render_report_formats_cells() -> None:
    report = Report(
        scenario_title="t",
        strategies=[_strategy_report(0.7, "Budget is fixed")],
        comparison_note="",
        usage=Usage(),
    )
    text = _render_text(report)
    assert "70% (40\u201389%)" in text
    assert "9/10" in text
    assert "88,000" in text
    assert "Salary (median)" in text
    assert "Budget is fixed" in text


def test_render_report_handles_unscored_strategy() -> None:
    report = Report(
        scenario_title="t",
        strategies=[_strategy_report(None, None)],
        comparison_note="",
        usage=Usage(),
    )
    assert "n/a" in _render_text(report)


def test_render_usage_line() -> None:
    usage = Usage(calls=12, input_tokens=1000, output_tokens=500, cost_usd=0.0123)
    assert render_usage(usage) == "12 calls \u00b7 1,000 in / 500 out tokens \u00b7 est. $0.0123"
