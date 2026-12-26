import asyncio
import json
from collections.abc import Coroutine, Sequence
from pathlib import Path
from typing import Any

import pytest
from convosim import cli
from convosim.analysis.advice import Answer
from convosim.analysis.exchanges import Exchange, Moment
from convosim.analysis.game_plan import GamePlan
from convosim.analysis.report import Report, StrategyReport
from convosim.analysis.stats import NumericSummary
from convosim.cli_render import render_failures, render_plan, render_report, render_usage
from convosim.models import Run, RunStatus, Usage
from convosim.providers.base import ChatMessage, Completion, ProviderConfig, ProviderError
from convosim.providers.fake import FAKE_CONFIG, FakeProvider, Responder
from convosim.scenario_io import scenario_to_yaml
from convosim.templates import load_template
from rich.console import Console
from rich.text import Text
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
    result = runner.invoke(cli.app, [*FAKE_RUN, "--runs", "101"])
    assert result.exit_code == 2
    assert "100" in result.output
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

    async def aclose(self) -> None:
        return None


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
    priced = FAKE_CONFIG.model_copy(update={"input_usd_per_mtok": 1.0})
    assert (
        render_usage(usage, priced)
        == "12 calls \u00b7 1,000 in / 500 out tokens \u00b7 est. $0.0123"
    )


def test_render_usage_marks_local_models_free() -> None:
    assert render_usage(Usage(calls=1), FAKE_CONFIG).endswith("free (local)")


def test_render_usage_marks_unpriced_hosted_models_unknown() -> None:
    hosted = FAKE_CONFIG.model_copy(update={"kind": "hosted"})
    assert render_usage(Usage(calls=1), hosted).endswith("cost unknown")


def _run(strategy: str, status: RunStatus, error: str | None = None) -> Run:
    return Run(id=f"{strategy}-{status}", strategy=strategy, seed=0, status=status, error=error)


def test_render_failures_summarises_unscored_runs_per_strategy() -> None:
    runs = [
        _run("Soft", "failed", "boom"),
        _run("Soft", "failed", "boom"),
        _run("Soft", "extraction_failed", "bad json"),
        _run("Soft", "completed"),
        _run("Firm", "completed"),
    ]
    assert render_failures(runs) == ["Soft: 2 failed, 1 extraction_failed. Most common error: boom"]


def test_render_failures_escapes_markup() -> None:
    lines = render_failures([_run("[b]Soft", "failed", "[/x] broke")])
    assert lines == ["\\[b]Soft: 1 failed. Most common error: \\[/x] broke"]


def test_render_failures_is_empty_when_everything_was_scored() -> None:
    assert render_failures([_run("Soft", "completed")]) == []


class _RecordingProvider(FakeProvider):
    def __init__(self, config: ProviderConfig, responder: Responder | None = None) -> None:
        super().__init__(responder, config)
        self.closed = False
        self.checked_models: list[str | None] = []

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        temperature: float = 0.8,
        json_schema: dict[str, Any] | None = None,
    ) -> Completion:
        if messages[-1]["content"] == cli.CHECK_PROMPT:
            self.checked_models.append(model)
        return await super().complete(
            messages, model=model, temperature=temperature, json_schema=json_schema
        )

    async def aclose(self) -> None:
        self.closed = True


def _install(monkeypatch: pytest.MonkeyPatch, responder: Responder | None = None) -> list[Any]:
    created: list[_RecordingProvider] = []

    def factory(config: ProviderConfig) -> _RecordingProvider:
        provider = _RecordingProvider(config, responder)
        created.append(provider)
        return provider

    monkeypatch.setattr(cli, "create_provider", factory)
    return created


def test_provider_is_closed_after_a_run(monkeypatch: pytest.MonkeyPatch) -> None:
    created = _install(monkeypatch)
    result = runner.invoke(cli.app, [*FAKE_RUN, "--runs", "1"])
    assert result.exit_code == 0, result.output
    assert created[0].closed


def test_provider_is_closed_when_the_pre_run_check_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        raise ProviderError("down")

    created = _install(monkeypatch, refuse)
    result = runner.invoke(cli.app, [*FAKE_RUN, "--runs", "1"])
    assert result.exit_code == 2
    assert created[0].closed


def test_every_distinct_model_is_checked_before_running(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    scenario = load_template("salary_negotiation")
    dana = scenario.counterparts[0].model_copy(update={"model": "dana-model"})
    path = tmp_path / "scenario.yaml"
    path.write_text(
        scenario_to_yaml(scenario.model_copy(update={"counterparts": [dana]})), encoding="utf-8"
    )
    created = _install(monkeypatch)
    args = ["run", str(path), "--provider", "fake", "--runs", "1", "--judge-model", "judge-model"]
    result = runner.invoke(cli.app, [*args, "--model", "main-model"])
    assert result.exit_code == 0, result.output
    assert created[0].checked_models == ["main-model", "judge-model", "dana-model"]


def test_max_cost_requires_prices() -> None:
    result = runner.invoke(cli.app, [*FAKE_RUN, "--max-cost", "1"])
    assert result.exit_code == 2
    assert "needs token prices for provider 'fake'" in result.output
    assert "input_usd_per_mtok and output_usd_per_mtok in convosim.toml" in result.output


def test_max_cost_is_accepted_for_priced_providers(tmp_path: Path) -> None:
    config = tmp_path / "convosim.toml"
    config.write_text("[providers.fake]\ninput_usd_per_mtok = 0.1\n", encoding="utf-8")
    result = runner.invoke(
        cli.app, [*FAKE_RUN, "--runs", "1", "--max-cost", "100", "--config", str(config)]
    )
    assert result.exit_code == 0, result.output
    assert "est. $" in result.output


def test_run_reports_failures_and_exits_1_when_nothing_was_scored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(
        messages: Sequence[ChatMessage], model: str | None, json_schema: dict[str, Any] | None
    ) -> str:
        if messages[-1]["content"] == cli.CHECK_PROMPT:
            return "OK"
        raise ProviderError("model exploded")

    _install(monkeypatch, broken)
    result = runner.invoke(cli.app, [*FAKE_RUN, "--runs", "2"])
    assert result.exit_code == 1
    assert "Market data first: 2 failed. Most common error: model exploded" in result.output
    assert "simulated conversations" in result.output.lower()


def test_render_plan_says_what_to_say_and_what_nothing_answered() -> None:
    def moment(text: str) -> Moment:
        return Moment(run_id="direct-000", turn_index=0, speaker="Alex", text=text)

    exchange = Exchange(
        before=moment("Why [b]now[/b]?"),
        said=moment("The review is due."),
        reaction=moment("Fine."),
        key="due",
    )
    plan = GamePlan(
        strategy="Direct",
        needs_agreement=True,
        caution="Few met the goal.",
        openings=[moment("Can we talk?")],
        answers=[
            Answer(concern="Bad timing", also=["No time"], run_ids=["a", "b"], exchange=exchange),
            Answer(concern="Too expensive", run_ids=["c"]),
        ],
        request=exchange,
        fallback=exchange,
        contrasts=[],
        targets={},
    )

    lines = [Text.from_markup(line).plain for line in render_plan(plan)]

    assert lines == [
        "Few met the goal.",
        "Open with Direct: \u201cCan we talk?\u201d",
        "Bad timing / No time (came up in 2).",
        "  They say: \u201cWhy [b]now[/b]?\u201d",
        "  You say: \u201cThe review is due.\u201d",
        "Too expensive (came up in 1). No good reply turned up.",
        "Ask for it.",
        "  You say: \u201cThe review is due.\u201d",
        "If that is out of reach, settle for less.",
        "  You say: \u201cThe review is due.\u201d",
    ]
