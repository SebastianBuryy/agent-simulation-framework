"""How the command line hands over its results, on screen and as files."""

import io
import json
import sys
from pathlib import Path

from rich.console import Console
from rich.markup import escape

from convosim.cli_render import render_failures, render_plan, render_report, render_usage
from convosim.providers.base import ProviderConfig
from convosim.simulation import SimulationResult


def accept_any_text() -> None:
    """Prints a question mark for a character that the output has no code for.

    Windows gives redirected output a small character set. One emoji from a model would
    otherwise end the program before the report is shown.
    """
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="replace")


def check_writable(path: Path) -> None:
    """Raises `ValueError` if `path` cannot be written, before any work goes into its content."""
    is_new = not path.exists()
    try:
        path.open("a").close()
    except OSError as error:
        raise ValueError(f"cannot write to {path}: {error.strerror or error}") from error
    if is_new:
        path.unlink()


def show_result(console: Console, result: SimulationResult, config: ProviderConfig) -> None:
    report = result.report
    console.print(render_report(report))
    if report.comparison_note:
        console.print(f"\n{escape(report.comparison_note)}")
    if report.plan and (lines := render_plan(report.plan)):
        console.print("\n[bold]Your game plan[/bold]")
        for line in lines:
            console.print(line, highlight=False)
        console.print()
    if result.stopped_because:
        console.print(f"\n{escape(result.stopped_because)}", style="red", highlight=False)
    for line in render_failures(result.runs):
        console.print(f"[dim]{line}[/dim]", highlight=False)
    console.print(f"[dim]{report.disclaimer}[/dim]")
    console.print(f"[dim]{escape(render_usage(report.usage, config))}[/dim]")


def save_result(result: SimulationResult, path: Path) -> None:
    """Writes the report and every run as JSON."""
    payload = {
        "report": result.report.model_dump(mode="json"),
        "runs": [run.model_dump(mode="json") for run in result.runs],
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
