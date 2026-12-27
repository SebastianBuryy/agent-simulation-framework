"""Command line interface: `convosim run`, `new`, `templates` and `providers`."""

import asyncio
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeElapsedColumn

from convosim.analysis.report import build_report
from convosim.builder import (
    Answered,
    DraftFailed,
    DraftResult,
    draft_scenario,
    find_hints,
    find_questions,
)
from convosim.cli_output import accept_any_text, check_writable, save_result, show_result
from convosim.cli_render import render_providers
from convosim.models import ParamValue, Run, Scenario
from convosim.providers.base import Provider, ProviderConfig, ProviderError
from convosim.providers.registry import create_provider, load_provider_configs
from convosim.scenario_io import (
    ScenarioError,
    load_scenario,
    parse_param_value,
    resolve_parameters,
    scenario_to_yaml,
)
from convosim.simulation import (
    DEFAULT_RUNS_PER_STRATEGY,
    Budget,
    RunFinished,
    SimulationEvent,
    SimulationResult,
    default_budget,
    run_simulation,
)
from convosim.templates import list_templates, load_template

EXIT_USAGE = 2
EXIT_NO_RESULTS = 1
EXIT_INTERRUPTED = 130
CHECK_PROMPT = "Reply with OK."

app = typer.Typer(
    name="convosim",
    help="Run a conversation many times before you have it once.",
    no_args_is_help=True,
    add_completion=False,
)
templates_app = typer.Typer(help="Bundled scenario templates.", no_args_is_help=True)
providers_app = typer.Typer(help="Model providers.", no_args_is_help=True)
app.add_typer(templates_app, name="templates")
app.add_typer(providers_app, name="providers")

_out = Console()
_err = Console(stderr=True)

ConfigOption = Annotated[Path | None, typer.Option("--config", help="Provider config file (TOML).")]


@app.callback()
def main() -> None:
    accept_any_text()


@contextmanager
def _reported_errors() -> Generator[None]:
    """Shows expected failures as one line and exits with the usage code."""
    try:
        yield
    except (ScenarioError, ProviderError, ValueError) as error:
        _err.print(f"Error: {escape(str(error))}", style="red", highlight=False, soft_wrap=True)
        raise typer.Exit(EXIT_USAGE) from error


@app.command()
def run(
    scenario_path: Annotated[
        Path | None, typer.Argument(help="Scenario YAML file. Omit when using --template.")
    ] = None,
    template: Annotated[str | None, typer.Option(help="Bundled template id.")] = None,
    runs: Annotated[
        int, typer.Option(help="Conversations to simulate per strategy.")
    ] = DEFAULT_RUNS_PER_STRATEGY,
    provider: Annotated[str, typer.Option(help="Provider name.")] = "ollama",
    model: Annotated[str | None, typer.Option(help="Override the provider's model.")] = None,
    judge_model: Annotated[
        str | None, typer.Option(help="Model used to judge finished conversations.")
    ] = None,
    param: Annotated[
        list[str] | None, typer.Option(help="Parameter override as key=value. Repeatable.")
    ] = None,
    seed: Annotated[int, typer.Option(help="Base seed for reproducible runs.")] = 0,
    max_cost: Annotated[
        float | None, typer.Option(help="Stop making calls after this estimated cost in USD.")
    ] = None,
    out: Annotated[Path | None, typer.Option(help="Write the report and runs as JSON.")] = None,
    config: ConfigOption = None,
) -> None:
    """Simulates every strategy of a scenario and reports the odds."""
    with _reported_errors():
        if out is not None:
            check_writable(out)
        scenario = _load_source(scenario_path, template)
        scenario = resolve_parameters(scenario, _parse_params(scenario, param or []))
        selected = _select_config(provider, model, config)
        if max_cost is not None and not selected.is_priced:
            raise ProviderError(
                f"--max-cost needs token prices for provider '{selected.name}'. "
                "Set input_usd_per_mtok and output_usd_per_mtok in convosim.toml."
            )
        active = create_provider(selected)
        budget = default_budget(scenario, runs * len(scenario.strategies), max_cost_usd=max_cost)
        result = asyncio.run(_check_and_simulate(scenario, active, runs, judge_model, seed, budget))
    try:
        show_result(_out, result, selected)
    finally:
        if out is not None:
            save_result(result, out)
            _out.print(f"Wrote {escape(str(out))}")
    planned = runs * len(scenario.strategies)
    if len(result.runs) < planned:
        _out.print(f"Stopped early, after {len(result.runs)} of {planned} conversations.")
        raise typer.Exit(EXIT_INTERRUPTED)
    if all(strategy.runs_scored == 0 for strategy in result.report.strategies):
        raise typer.Exit(EXIT_NO_RESULTS)


@app.command()
def new(
    description: Annotated[str, typer.Argument(help="The conversation, in your own words.")],
    out: Annotated[Path, typer.Option("--out", help="Where to write the draft.")] = Path(
        "scenario.yaml"
    ),
    provider: Annotated[str, typer.Option(help="Provider name.")] = "ollama",
    model: Annotated[str | None, typer.Option(help="Model, if not the provider's own.")] = None,
    ask: Annotated[bool, typer.Option("--ask", help="Answer a few short questions first.")] = False,
    config: ConfigOption = None,
) -> None:
    """Drafts a scenario from a description, for you to edit and run."""
    with _reported_errors():
        if out.exists():
            raise ValueError(f"{out} already exists, choose another file with --out")
        check_writable(out)
        configs = load_provider_configs(config)
        if provider not in configs:
            raise ValueError(f"unknown provider '{provider}'")
        try:
            result = asyncio.run(_draft(description, configs[provider], model, ask=ask))
        except DraftFailed as error:
            raise ValueError(str(error)) from error
        out.write_text(scenario_to_yaml(result.scenario), encoding="utf-8")
    _out.print(f"Wrote {escape(str(out))}. It makes up facts you did not give, so replace those.")
    _out.print(f"Then run: convosim run {escape(str(out))}")
    for hint in find_hints(result.scenario):
        _out.print(f"{hint.field}: {hint.message}", markup=False)


async def _draft(
    description: str, config: ProviderConfig, model: str | None, *, ask: bool
) -> DraftResult:
    provider = create_provider(config)
    try:
        questions, _ = await find_questions(description, provider, model=model) if ask else ([], 0)
        if questions:
            _out.print("Press Enter to skip a question.")
        answers = [
            Answered(question=question, answer=typer.prompt(question, "", show_default=False))
            for question in questions
        ]
        return await draft_scenario(description, provider, answers=answers, model=model)
    finally:
        await provider.aclose()


@templates_app.command("list")
def templates_list() -> None:
    """Lists the bundled templates."""
    for info in list_templates():
        _out.print(f"[bold]{info.id}[/bold]  {info.title}", highlight=False)


@templates_app.command("show")
def templates_show(template_id: Annotated[str, typer.Argument(help="Template id.")]) -> None:
    """Prints a template as YAML, ready to copy and edit."""
    with _reported_errors():
        text = scenario_to_yaml(load_template(template_id))
    typer.echo(text, nl=False)


@providers_app.command("list")
def providers_list(config: ConfigOption = None) -> None:
    """Lists the configured providers."""
    with _reported_errors():
        configs = load_provider_configs(config)
    _out.print(render_providers(configs.values()))


@providers_app.command("check")
def providers_check(
    name: Annotated[str, typer.Argument(help="Provider name.")] = "ollama",
    config: ConfigOption = None,
) -> None:
    """Sends one tiny completion to confirm the provider is reachable."""
    with _reported_errors():
        active = create_provider(_select_config(name, None, config))
        asyncio.run(_check_and_close(active))
    _out.print(f"[green]ok[/green] {name} ({active.config.model})")


def _load_source(path: Path | None, template: str | None) -> Scenario:
    if path is not None and template is None:
        return load_scenario(path)
    if template is not None and path is None:
        return load_template(template)
    raise ScenarioError("provide exactly one of SCENARIO_PATH or --template")


def _parse_params(scenario: Scenario, pairs: list[str]) -> dict[str, ParamValue]:
    declared = {p.name: p for p in scenario.parameters}
    values: dict[str, ParamValue] = {}
    for pair in pairs:
        key, separator, raw = pair.partition("=")
        if not separator or not key:
            raise ScenarioError(f"parameter '{pair}' must be written as key=value")
        if key not in declared:
            raise ScenarioError(f"unknown parameter '{key}'")
        values[key] = parse_param_value(declared[key], raw)
    return values


def _select_config(name: str, model: str | None, config_path: Path | None) -> ProviderConfig:
    configs = load_provider_configs(config_path)
    if name not in configs:
        raise ProviderError(f"unknown provider '{name}'. Available: {', '.join(sorted(configs))}")
    selected: ProviderConfig = configs[name]
    if model is not None:
        selected = selected.model_copy(update={"model": model})
    return selected


async def _check(provider: Provider, model: str | None = None) -> None:
    await provider.complete([{"role": "user", "content": CHECK_PROMPT}], model=model)


async def _check_and_close(provider: Provider) -> None:
    try:
        await _check(provider)
    finally:
        await provider.aclose()


def _models_in_use(scenario: Scenario, default_model: str, judge_model: str | None) -> list[str]:
    """The distinct models a simulation will call, in the order they are first needed."""
    candidates = [default_model, judge_model, *(p.model for p in scenario.participants())]
    return list(dict.fromkeys(name for name in candidates if name))


async def _check_and_simulate(
    scenario: Scenario,
    provider: Provider,
    runs: int,
    judge_model: str | None,
    seed: int,
    budget: Budget,
) -> SimulationResult:
    """Runs on one event loop so the provider's connection pool is never reused across loops."""
    try:
        if provider.config.kind == "local":
            for model in _models_in_use(scenario, provider.config.model, judge_model):
                await _check(provider, model)
        return await _simulate(scenario, provider, runs, judge_model, seed, budget)
    finally:
        await provider.aclose()


async def _simulate(
    scenario: Scenario,
    provider: Provider,
    runs: int,
    judge_model: str | None,
    seed: int,
    budget: Budget,
) -> SimulationResult:
    columns = (
        TextColumn("{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
    )
    with Progress(*columns, console=_out, transient=True) as progress:
        tasks = {
            strategy.name: progress.add_task(escape(strategy.name), total=runs)
            for strategy in scenario.strategies
        }
        finished: list[Run] = []

        async def on_event(event: SimulationEvent) -> None:
            if isinstance(event, RunFinished):
                finished.append(event.run)
                progress.advance(tasks[event.run.strategy])

        try:
            return await run_simulation(
                scenario,
                provider,
                runs_per_strategy=runs,
                judge_model=judge_model,
                base_seed=seed,
                budget=budget,
                on_event=on_event,
            )
        except asyncio.CancelledError:
            # Ctrl+C cancels this task. The conversations that finished are still worth a report.
            task = asyncio.current_task()
            if not finished or task is None:
                raise
            task.uncancel()
    finished.sort(key=lambda run: run.id)
    return SimulationResult(finished, build_report(scenario, finished))
