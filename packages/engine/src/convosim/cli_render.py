"""Pure helpers that turn reports and configurations into Rich renderables."""

from collections import Counter
from collections.abc import Iterable

from rich.markup import escape
from rich.table import Table

from convosim.analysis.exchanges import Moment
from convosim.analysis.game_plan import GamePlan
from convosim.analysis.report import Report, StrategyReport
from convosim.models import Run, Usage
from convosim.providers.base import ProviderConfig

_NOT_AVAILABLE = "n/a"
_UNSCORED_STATUSES = ("failed", "extraction_failed", "aborted")


def render_report(report: Report) -> Table:
    """One row per strategy, with a median column for every numeric outcome."""
    outcomes = _numeric_outcomes(report.strategies)
    table = Table(title=escape(report.scenario_title), title_justify="left")
    table.add_column("Strategy", style="bold", no_wrap=True)
    table.add_column("Success rate", justify="right", no_wrap=True)
    table.add_column("Scored", justify="right")
    has_compromises = any(strategy.compromises for strategy in report.strategies)
    if has_compromises:
        table.add_column("Compromise", justify="right")
    for name in outcomes:
        table.add_column(f"{_humanise(name)} (median)", justify="right", overflow="fold")
    table.add_column("Top objection")
    for strategy in report.strategies:
        medians = [_median(strategy, name) for name in outcomes]
        table.add_row(
            escape(strategy.strategy),
            _success_rate(strategy),
            f"{strategy.runs_scored}/{strategy.runs_total}",
            *([str(strategy.compromises)] if has_compromises else []),
            *medians,
            escape(strategy.top_objections[0][0]) if strategy.top_objections else "-",
        )
    return table


def render_plan(plan: GamePlan) -> list[str]:
    """What to say in the real conversation, as markup-safe lines."""
    lines = [escape(plan.caution)] if plan.caution else []
    if plan.strategy and plan.openings:
        lines.append(f"[bold]Open with {escape(plan.strategy)}:[/bold] {_quote(plan.openings[0])}")
    for answer in plan.answers:
        missing = "" if answer.exchange else " No good reply turned up."
        count = len(answer.run_ids)
        concern = escape(" / ".join([answer.concern, *answer.also]))
        lines.append(f"[bold]{concern}[/bold] (came up in {count}).{missing}")
        if answer.exchange:
            lines.append(f"  They say: {_quote(answer.exchange.before)}")
            lines.append(f"  You say: {_quote(answer.exchange.said)}")
    if plan.request:
        lines.append(f"[bold]{'Ask for it' if plan.needs_agreement else 'Say it'}.[/bold]")
        lines.append(f"  You say: {_quote(plan.request.said)}")
    if plan.fallback:
        lines.append("[bold]If that is out of reach, settle for less.[/bold]")
        lines.append(f"  You say: {_quote(plan.fallback.said)}")
    return lines


def render_failures(runs: Iterable[Run]) -> list[str]:
    """One markup-safe line per strategy that has runs without a score."""
    unscored: dict[str, list[Run]] = {}
    for run in runs:
        if run.status != "completed":
            unscored.setdefault(run.strategy, []).append(run)
    return [_failure_line(strategy, group) for strategy, group in unscored.items()]


def render_usage(usage: Usage, config: ProviderConfig) -> str:
    return (
        f"{usage.calls:,} calls \u00b7 {usage.input_tokens:,} in / "
        f"{usage.output_tokens:,} out tokens \u00b7 {_cost(usage, config)}"
    )


def render_providers(configs: Iterable[ProviderConfig]) -> Table:
    table = Table()
    for column in ("Name", "Kind", "Base URL", "Model", "Concurrency"):
        table.add_column(column)
    for config in configs:
        table.add_row(
            config.name, config.kind, config.base_url, config.model, str(config.concurrency)
        )
    return table


def _quote(moment: Moment) -> str:
    return f"\u201c{escape(moment.text)}\u201d"


def _failure_line(strategy: str, runs: list[Run]) -> str:
    counts = Counter(run.status for run in runs)
    summary = ", ".join(
        f"{counts[status]} {status}" for status in _UNSCORED_STATUSES if counts[status]
    )
    line = f"{escape(strategy)}: {summary}."
    errors = Counter(run.error for run in runs if run.error)
    if errors:
        line += f" Most common error: {escape(errors.most_common(1)[0][0])}"
    return line


def _cost(usage: Usage, config: ProviderConfig) -> str:
    if config.is_priced:
        return f"est. ${usage.cost_usd:.4f}"
    return "free (local)" if config.kind == "local" else "cost unknown"


def _numeric_outcomes(strategies: Iterable[StrategyReport]) -> list[str]:
    names = {name: None for strategy in strategies for name in strategy.numeric}
    return list(names)


def _success_rate(strategy: StrategyReport) -> str:
    if strategy.success_rate is None:
        return _NOT_AVAILABLE
    low, high = strategy.interval
    return f"{strategy.success_rate * 100:.0f}% ({low * 100:.0f}\u2013{high * 100:.0f}%)"


def _median(strategy: StrategyReport, outcome: str) -> str:
    summary = strategy.numeric.get(outcome)
    if summary is None:
        return _NOT_AVAILABLE
    median = summary.median
    return f"{median:,.0f}" if median.is_integer() else f"{median:,.2f}"


def _humanise(name: str) -> str:
    return name.replace("_", " ").capitalize()
