# M1 – Engine Core + CLI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A scenario-agnostic, fully tested Python engine (`convosim`) that runs multi-persona conversations many times per strategy against any OpenAI-compatible model, extracts the outcomes, and prints an odds report. It is usable end to end via `convosim run`.

**Architecture:**
- A uv workspace with one package, `packages/engine`, laid out as `src/convosim`.
- The models are pure Pydantic types. Providers sit behind a small async `Provider` protocol, with an OpenAI-compatible implementation and a fake one.
- The conversation loop and the judge are async functions. `run_simulation` fans runs out with `asyncio`, enforces a budget, and emits events (M2's SSE will reuse them).
- Stats are pure functions. The CLI is a thin Typer and Rich layer.

**Tech Stack:** Python ≥ 3.13, uv, Pydantic v2, `openai` SDK (async), httpx (`MockTransport` for tests), PyYAML, Typer, Rich, pytest + pytest-asyncio, Ruff, Pyright (strict).

**Spec:** `docs/superpowers/specs/2026-12-21-conversation-simulator-design.md` (M1 = §14 item 1). Read §8 before starting any task.

## Global Constraints

- No agent frameworks (AutoGen, LangGraph, Microsoft Agent Framework, smolagents, CrewAI). Libraries only.
- No unbounded loops around model calls:
  - provider retries: at most 4 attempts;
  - judge repair retries: at most 2;
  - every simulation has a budget.
- No LLM call to choose the next speaker (spec §8.2).
- Every LLM output that feeds data is validated with Pydantic or explicit validators. No regex JSON scraping.
- The engine must not import from any API or DB code. Nothing in `convosim` may mention salary outside `templates/`.
- Defaults (spec §8.1 / §14):
  - `max_turns` = 12;
  - runs per strategy default 10, cap **25 on `local`** providers and **100 on `hosted`** ones;
  - strategies 1–4, counterparts 1–5;
  - end marker is the literal `[END]`.
- Provider concurrency defaults: `local` 2, `hosted` 8. Retry on 429/5xx/connection errors with exponential backoff + jitter.
- Copy must say "in simulation"; never claim real-world prediction.
- Must work on Windows (PowerShell / Git Bash): forward-slash paths in scripts, UTF-8 file IO (`encoding="utf-8"` everywhere).
- Commits: no Claude co-author or "Generated with" lines. Work on branch `v1-design` (or a branch off it).
- Pyright strict on `packages/engine/src`. Ruff lint + format clean.

## Review Focus

1. **A model prefixes its reply with its own name or writes other people's lines** (`"Dana: Sure.\nAlex: Great!"`). The recorded turn must be just Dana's text, without the prefix and cut off before the other speaker's line. The test is in Task 6.
2. **Ollama isn't running, or the model isn't pulled.** `convosim run`/`providers check` must exit with code 2 and a one-line, actionable message (e.g. "is Ollama running?" / "ollama pull <model>"), not a traceback. Tests are in Task 5 (error mapping) and Task 12 (CLI exit code).
3. **A persona returns an empty reply or only `[END]`.** No empty turn is recorded and nothing loops forever. A run with zero spoken turns is marked `failed` ("empty conversation") with no judge call. Tests are in Tasks 7 and 10.
4. **The judge returns loosely formatted values** (`"12%"`, `"82,000"`, `"Accepted"` for category `accepted`, `"yes"` for a boolean). These are coerced. Values that truly don't match trigger the repair retry, not a crash. Tests are in Tasks 4 and 8.
5. **The user passes bad parameter values on the CLI** (`--param current_salary=70k`, an out-of-range number, an unknown name). The error names the parameter and the expected type or range, and exits with code 2. Tests are in Tasks 2 and 12.

---

## File map

```
pyproject.toml                         # uv workspace root + ruff/pyright/pytest config
.github/workflows/engine.yml           # CI: ruff, pyright, pytest
packages/engine/
  pyproject.toml                       # package "convosim", script entry `convosim`
  src/convosim/
    __init__.py
    models/__init__.py                 # re-exports
    models/scenario.py                 # Parameter, Persona, Strategy, OutcomeSpec, Condition, ParamRef, SuccessRule, Limits, Scenario
    models/run.py                      # Turn, Usage, TurningPoint, RunAnalysis, RunStatus, Run
    scenario_io.py                     # load/dump YAML, resolve_parameters, parse_param_value
    rules.py                           # evaluate_rule
    outcomes.py                        # validate_outcome_values, OutcomeValidationError
    providers/__init__.py
    providers/base.py                  # ChatMessage, Completion, Provider, ProviderConfig, ProviderError
    providers/openai_compat.py         # OpenAICompatProvider
    providers/fake.py                  # FakeProvider, default_fake_responder
    providers/registry.py              # BUILTIN_PROVIDERS, load_provider_configs, create_provider
    conversation/__init__.py
    conversation/speaker.py            # SpeakerState, next_speaker
    conversation/cleaning.py           # clean_reply
    conversation/prompts.py            # build_participant_messages, build_judge_messages
    conversation/loop.py               # ConversationResult, run_conversation
    analysis/__init__.py
    analysis/judge.py                  # judge_run, JudgeFailed
    analysis/stats.py                  # wilson_interval, NumericSummary, summarise_numeric, intervals_overlap
    analysis/report.py                 # StrategyReport, Report, build_report
    simulation.py                      # Budget, BudgetExceeded, events, SimulationResult, run_simulation
    templates/__init__.py              # list_templates, load_template
    templates/salary_negotiation.yaml
    cli.py                             # Typer app
  tests/
    conftest.py                        # shared fixtures: minimal_scenario, fake providers
    test_scenario_models.py
    test_scenario_io.py
    test_rules.py
    test_outcomes.py
    test_providers.py
    test_speaker_and_cleaning.py
    test_conversation_loop.py
    test_judge.py
    test_stats_and_report.py
    test_simulation.py
    test_templates.py
    test_cli.py
    test_ollama_integration.py         # marked `ollama`, skipped by default
```

---

### Task 1: Archive the old code, scaffold the workspace, CI

**Files:**
- Delete: `backend/`, `frontend/`, `research/`, `library_code/`, `prefect.yaml`, `.prefectignore`, `.gitlab-ci.yml`, `.vscode/launch.json`
- Create: `pyproject.toml`, `packages/engine/pyproject.toml`, `packages/engine/src/convosim/__init__.py`, `packages/engine/tests/test_smoke.py`, `.github/workflows/engine.yml`
- Modify: `.gitignore` (add `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `*.egg-info/`, `convosim.toml`, `reports/`)

**Interfaces:**
- Produces: the importable package `convosim` with `__version__ = "0.1.0"`. The commands `uv run pytest`, `uv run ruff check`, `uv run pyright` work from the repo root.

- [ ] **Step 1: Ensure uv is installed.** Run `uv --version`. If it's missing, ask the user to approve `winget install --id=astral-sh.uv -e` (or `pip install uv`). Expected: `uv 0.x` or newer.
- [ ] **Step 2: Archive.**
  - Run `git tag v0-sweng-archive main`, then delete the listed paths with `git rm -r`.
  - Keep `LICENSE`, `README.md`, `CLAUDE.md` and `docs/`.
  - Expected: `git status` shows only deletions.
- [ ] **Step 3: Root `pyproject.toml`.**
  - `[tool.uv.workspace] members = ["packages/*"]`, plus `[tool.uv.sources] convosim = { workspace = true }`.
  - Dev dependency group: `pytest>=8`, `pytest-asyncio>=0.25`, `ruff>=0.8`, `pyright>=1.1.390`.
  - `[tool.pytest.ini_options]`: `asyncio_mode = "auto"`, `testpaths = ["packages/engine/tests"]`, `markers = ["ollama: needs a local Ollama server"]`, `addopts = "-m 'not ollama'"`.
  - `[tool.ruff]`: `line-length = 100`, `target-version = "py313"`, lint `select = ["E","F","I","UP","B","SIM","ASYNC","RUF"]`.
  - `[tool.pyright]`: `include = ["packages/engine/src"]`, `typeCheckingMode = "strict"`, `pythonVersion = "3.13"`.
- [ ] **Step 4: `packages/engine/pyproject.toml`.**
  - Name `convosim`, `requires-python = ">=3.13"`, hatchling build backend, `[project.scripts] convosim = "convosim.cli:app"`.
  - Dependencies: `pydantic>=2.10`, `openai>=1.60`, `httpx>=0.27`, `pyyaml>=6`, `typer>=0.15`, `rich>=13`.
  - Make `templates/*.yaml` included in the wheel.
- [ ] **Step 5: Write `tests/test_smoke.py`:** `def test_version(): import convosim; assert convosim.__version__ == "0.1.0"`.
- [ ] **Step 6: Run `uv sync` then `uv run pytest -q`.** Expected: `1 passed`. (`cli.py` doesn't exist yet; the script entry is resolved lazily, so this is fine.)
- [ ] **Step 7: `.github/workflows/engine.yml`.**
  - On push and pull_request: `astral-sh/setup-uv`, then `uv sync`, `uv run ruff check`, `uv run ruff format --check`, `uv run pyright`, `uv run pytest -q`.
  - Ubuntu and windows-latest matrix.
- [ ] **Step 8: Run `uv run ruff check && uv run ruff format --check && uv run pyright`.** Expected: all clean.
- [ ] **Step 9: Commit:** `chore: archive v0 code and scaffold convosim uv workspace`.

---

### Task 2: Scenario models, YAML IO, parameter resolution

**Files:**
- Create: `src/convosim/models/scenario.py`, `src/convosim/models/__init__.py`, `src/convosim/scenario_io.py`
- Test: `tests/test_scenario_models.py`, `tests/test_scenario_io.py`, `tests/conftest.py`

**Interfaces:**
- Produces, in `models/scenario.py`. All models use `model_config = ConfigDict(extra="forbid", frozen=True)`.
  - **`Parameter`**
    - `name: str` (identifier regex `^[a-z][a-z0-9_]*$`), `label: str`
    - `type: Literal["number","text","choice"]`
    - `default: float | str`, `unit: str | None = None`
    - `min: float | None = None`, `max: float | None = None`, `choices: list[str] | None = None`
    - Validator: `choice` requires non-empty `choices` and `default` ∈ `choices`; `number` requires a numeric default within min/max.
  - **`Persona`**
    - `name: str`, `role: str`, `public_profile: str`, `private_brief: str`
    - `joins_at_turn: int = 0` (≥0), `moods: list[str] = []`, `model: str | None = None`
  - **`Strategy`**: `name: str`, `instructions: str`
  - **`OutcomeSpec`**
    - `name: str` (identifier regex), `description: str`
    - `type: Literal["boolean","number","category","text"]`, `categories: list[str] | None = None` (required iff `category`)
  - **`ParamRef`**: `param: str`
  - **`Condition`**
    - `outcome: str`, `op: Literal["==","!=",">=","<=",">","<","in"]`
    - `value: bool | float | str | list[str] | ParamRef`
  - **`SuccessRule`**: `all_of: list[Condition] = []`, `any_of: list[Condition] = []`. Validator: exactly one of the two is non-empty.
  - **`Limits`**: `max_turns: int = 12` (2–40)
  - **`Scenario`**
    - `schema_version: Literal[1] = 1`, `id: str`, `title: str`, `situation: str`
    - `parameters: list[Parameter] = []`, `parameter_values: dict[str, float | str] = {}`
    - `protagonist: Persona`, `counterparts: list[Persona]` (1–5), `strategies: list[Strategy]` (1–4)
    - `outcomes: list[OutcomeSpec]` (≥1), `success_rule: SuccessRule`, `limits: Limits = Limits()`
    - Validators:
      - all persona names unique (case-insensitive), and none equal to `"system"`;
      - protagonist `joins_at_turn == 0`, and at least one counterpart has `joins_at_turn == 0`;
      - strategy names unique;
      - outcome names unique;
      - every `Condition.outcome` exists and is not `text`;
      - `in` requires a `list` value; ordering ops require number outcomes;
      - every `ParamRef.param` names a declared parameter.
    - Method `participants() -> list[Persona]` (protagonist first).
- Produces, in `scenario_io.py`:
  - `load_scenario(path: Path) -> Scenario`
  - `scenario_from_yaml(text: str) -> Scenario`
  - `scenario_to_yaml(s: Scenario) -> str`
  - `parse_param_value(p: Parameter, raw: str) -> float | str`
  - `resolve_parameters(s: Scenario, values: Mapping[str, float | str]) -> Scenario`
  - `class ScenarioError(ValueError)`
- `tests/conftest.py` fixture `minimal_scenario() -> Scenario`:
  - protagonist "Alex";
  - counterpart "Dana" (joins 0);
  - counterpart "Priya" (joins 4);
  - parameter `target` (number, default 10, min 0, max 100);
  - outcomes `agreed` (boolean), `raise_percent` (number), `deal_type` (category: raise, deferred, refused), `notes` (text);
  - rule `all_of [agreed == true, raise_percent >= {param: target}]`;
  - 2 strategies: "direct" and "soft";
  - the situation text contains `{{target}}`.

Used by all later tasks.

- [ ] **Step 1: Write the failing model tests** in `test_scenario_models.py`:
  - `test_minimal_scenario_valid` (the fixture builds);
  - `test_duplicate_persona_names_rejected` ("dana" vs "Dana" raises `ValidationError`);
  - `test_rule_on_text_outcome_rejected`;
  - `test_rule_unknown_param_rejected`;
  - `test_ordering_op_on_category_rejected`;
  - `test_success_rule_requires_exactly_one_list` (both empty → error; both set → error);
  - `test_too_many_strategies_rejected` (5 → error);
  - `test_choice_param_default_must_be_choice`.
- [ ] **Step 2: Run `uv run pytest packages/engine/tests/test_scenario_models.py -q`.** Expected: FAIL (import error).
- [ ] **Step 3: Implement `models/scenario.py`** with the above, and re-export it in `models/__init__.py`.
- [ ] **Step 4: Write the failing IO tests** in `test_scenario_io.py`:
  - `test_yaml_round_trip`: `scenario_from_yaml(scenario_to_yaml(s)) == s`.
  - `test_resolve_substitutes_placeholders`: with `{"target": 15}`, `"{{target}}"` in situation, briefs, `public_profile`, moods and strategy instructions becomes `"15"`. `parameter_values == {"target": 15.0}`. Numbers that are whole render without `.0`.
  - `test_resolve_uses_defaults`: an empty mapping gives `parameter_values == {"target": 10.0}`.
  - `test_resolve_unknown_placeholder_raises`: `"{{nope}}"` in the situation raises `ScenarioError` mentioning `nope`.
  - `test_resolve_unknown_param_name_raises`: `{"bogus": 1}` raises `ScenarioError` mentioning `bogus`.
  - `test_parse_param_value_number`: `"70000"` → `70000.0`; `"70,000"` → `70000.0`; `"70k"` raises `ScenarioError` whose message contains `current_salary` and `number` (use a Parameter named `current_salary`).
  - `test_parse_param_value_range`: `"150"` for `target` (max 100) raises `ScenarioError` containing `100`.
  - `test_parse_param_value_choice`: is case-insensitive and returns the canonical choice; a bad value lists the valid choices in the message.
- [ ] **Step 5: Run the IO tests.** Expected: FAIL.
- [ ] **Step 6: Implement `scenario_io.py`.**
  - Use `yaml.safe_load` / `yaml.safe_dump(sort_keys=False, allow_unicode=True)`, and `model_dump(mode="json", exclude_defaults=False)`.
  - Placeholder regex: `\{\{\s*([a-z][a-z0-9_]*)\s*\}\}`.
  - Substitution returns a new Scenario via `model_copy(update=...)`, rebuilding nested personas and strategies.
  - Wrap Pydantic `ValidationError` from YAML loading in `ScenarioError` with the file path.
- [ ] **Step 7: Run both test files.** Expected: PASS. Then run `uv run pyright`. Expected: clean.
- [ ] **Step 8: Commit:** `feat(engine): scenario domain models, YAML IO and parameter resolution`.

---

### Task 3: Success rule evaluation

**Files:**
- Create: `src/convosim/rules.py`
- Test: `tests/test_rules.py`

**Interfaces:**
- Consumes: `SuccessRule`, `Condition`, `ParamRef` (Task 2).
- Produces: `evaluate_rule(rule: SuccessRule, outcome_values: Mapping[str, bool | float | str | None], parameter_values: Mapping[str, float | str]) -> bool`.

- [ ] **Step 1: Write the failing tests:**
  - `test_all_of_true` (`{"agreed": True, "raise_percent": 12}`, target 10 → True);
  - `test_all_of_false_when_one_fails` (raise 8 → False);
  - `test_any_of`;
  - `test_param_ref_resolved`;
  - `test_in_operator` (`deal_type in ["raise","deferred"]`);
  - `test_missing_or_none_outcome_is_false` (a `None` value makes its condition False, and it never raises);
  - `test_bool_equality_not_confused_with_numbers` (`agreed == 1` where agreed is True → condition uses the outcome type; an `== true` rule against `1.0` is False).
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement `evaluate_rule`.**
  - A pure function.
  - Resolve a `ParamRef` from `parameter_values`. A missing ref raises `KeyError`; that can't happen after scenario validation.
  - Comparison helpers use `operator`.
  - A type mismatch evaluates to False rather than raising.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit:** `feat(engine): success rule evaluation`.

---

### Task 4: Run models and outcome value validation

**Files:**
- Create: `src/convosim/models/run.py`, `src/convosim/outcomes.py`
- Test: `tests/test_outcomes.py`

**Interfaces:**
- Produces, in `models/run.py` (Pydantic, not frozen):
  - **`Turn`**: `index: int`, `speaker: str`, `text: str`. Speaker `"system"` is used for join notes; `index` counts spoken turns only, and a system note carries the index of the next spoken turn.
  - **`Usage`**: `calls: int = 0`, `input_tokens: int = 0`, `output_tokens: int = 0`, `cost_usd: float = 0.0`. Has `__add__`.
  - **`TurningPoint`**: `turn_index: int`, `reason: str`
  - **`RunAnalysis`**: `turning_point: TurningPoint | None`, `objections: list[str]`
  - **`RunStatus = Literal["completed","extraction_failed","failed","aborted"]`**
  - **`Run`**
    - `id: str`, `strategy: str`, `seed: int`, `status: RunStatus`
    - `turns: list[Turn] = []`, `outcome_values: dict[str, bool | float | str | None] = {}`
    - `success: bool | None = None`, `analysis: RunAnalysis | None = None`
    - `usage: Usage = Usage()`, `error: str | None = None`, `duration_s: float = 0.0`
- Produces, in `outcomes.py`:
  - `class OutcomeValidationError(ValueError)` (a message listing every problem, used verbatim as repair feedback);
  - `validate_outcome_values(specs: Sequence[OutcomeSpec], raw: Mapping[str, object]) -> dict[str, bool | float | str | None]`.

- [ ] **Step 1: Write the failing tests:**
  - **`test_coerces_loose_values`:**
    - `{"agreed": "yes", "raise_percent": "12%", "deal_type": "Raise", "notes": "ok"}` → `{"agreed": True, "raise_percent": 12.0, "deal_type": "raise", "notes": "ok"}`.
    - Also `"82,000"` → `82000.0`, `"true"`/`"no"`/`False` handled.
  - **`test_null_allowed`:** `None` for any outcome stays `None` (the judge may say "unknown").
  - **`test_reports_all_problems`:** `{"agreed": "maybe", "raise_percent": "lots", "deal_type": "promotion"}` (notes missing) raises `OutcomeValidationError`. The message contains `agreed`, `raise_percent`, `deal_type`, the allowed categories `raise, deferred, refused`, and `notes` (missing).
  - **`test_unknown_keys_ignored`:** an extra key `"foo"` is dropped silently.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Numbers: strip whitespace, `,`, `%` and currency symbols `£$€`, then `float()`.
  - Booleans: accept `true/false/yes/no` (case-insensitive) and real bools.
  - Categories: case-insensitive exact match after stripping.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit:** `feat(engine): run models and outcome value validation`.

---

### Task 5: Provider layer (protocol, fake, OpenAI-compatible, registry)

**Files:**
- Create: `src/convosim/providers/{__init__,base,fake,openai_compat,registry}.py`
- Test: `tests/test_providers.py`

**Interfaces:**
- Produces, in `providers/base.py`:
  - `ChatMessage = TypedDict("ChatMessage", {"role": Literal["system","user","assistant"], "content": str})`
  - `@dataclass(frozen=True) class Completion: text: str; input_tokens: int; output_tokens: int`
  - **`class ProviderConfig(BaseModel)`**
    - `name: str`, `kind: Literal["local","hosted"]`, `base_url: str`
    - `api_key_env: str | None = None` (None means use the literal key `"not-needed"`)
    - `model: str`, `max_concurrency: int | None = None` (None means `2` for local, `8` for hosted; exposed as property `concurrency`)
    - `input_usd_per_mtok: float = 0.0`, `output_usd_per_mtok: float = 0.0`, `timeout_s: float = 120.0`
    - Method `cost(input_tokens: int, output_tokens: int) -> float`.
  - **`class ProviderError(RuntimeError)`**, whose message is user-facing and actionable.
  - **`class Provider(Protocol)`**: `config: ProviderConfig`; `async def complete(self, messages: Sequence[ChatMessage], *, model: str | None = None, temperature: float = 0.8, json_schema: dict[str, Any] | None = None) -> Completion`. A non-None `json_schema` requests structured output.
- Produces, in `providers/fake.py`:
  - `Responder = Callable[[Sequence[ChatMessage], str | None, dict[str, Any] | None], str]`
  - `class FakeProvider` with `__init__(self, responder: Responder | None = None, config: ProviderConfig | None = None)` and `calls: list[tuple[list[ChatMessage], dict[str, Any] | None]]`. Token counts are `len(text)//4`.
  - `default_fake_responder` replies deterministically from a hash of the messages:
    - for a participant: 1–2 canned sentences, ending with `[END]` once the transcript has ≥6 turns;
    - for a json_schema request: a valid JSON object built from the schema's `outcomes` properties (bool / number 5–20 / first-or-hashed enum value / `"n/a"`), with `turning_point` and `objections`.
- Produces, in `providers/openai_compat.py`:
  - `class OpenAICompatProvider` with `__init__(self, config: ProviderConfig, *, http_client: httpx.AsyncClient | None = None)`.
  - It uses `openai.AsyncOpenAI(base_url=..., api_key=..., max_retries=0, timeout=config.timeout_s, http_client=http_client)`.
  - An `asyncio.Semaphore(config.concurrency)` guards each call.
- Produces, in `providers/registry.py`:
  - `BUILTIN_PROVIDERS: dict[str, ProviderConfig]`:
    - `ollama` (local, `http://localhost:11434/v1`, model `qwen3:8b`);
    - `groq` (hosted, `https://api.groq.com/openai/v1`, `GROQ_API_KEY`, `llama-3.1-8b-instant`);
    - `openrouter` (hosted, `https://openrouter.ai/api/v1`, `OPENROUTER_API_KEY`, `meta-llama/llama-3.1-8b-instruct`);
    - `fake` (local, `fake://`, model `fake`).
  - `load_provider_configs(config_path: Path | None = None) -> dict[str, ProviderConfig]`: built-ins overlaid by `[providers.<name>]` tables from TOML (`tomllib`). The path comes from the argument, else env `CONVOSIM_CONFIG`, else `./convosim.toml` if it exists.
  - `create_provider(config: ProviderConfig) -> Provider`: `fake://` gives a `FakeProvider`, anything else an `OpenAICompatProvider`.
  - A missing env var for `api_key_env` raises `ProviderError("Provider 'groq' needs the GROQ_API_KEY environment variable.")`.

Default model names are placeholders until the M3 benchmark (spec §15). Keep them only in `BUILTIN_PROVIDERS`.

- [ ] **Step 1: Write the failing tests.** Use `httpx.MockTransport` handlers that return OpenAI-shaped JSON (`{"choices":[{"message":{"content":"hi"}}],"usage":{"prompt_tokens":10,"completion_tokens":2}}`).
  - `test_complete_returns_text_and_usage`.
  - `test_json_schema_sent_as_response_format`: the handler asserts the request body `response_format == {"type":"json_schema","json_schema":{"name":"output","schema":<schema>}}`.
  - `test_retries_429_then_succeeds`: the handler returns 429 twice, then 200. The result is ok and there were 3 requests. Patch the backoff sleep to zero via a module-level `_sleep = asyncio.sleep` you monkeypatch.
  - `test_gives_up_after_4_attempts`: always 503 raises `ProviderError`, and the handler was hit exactly 4 times.
  - `test_connection_error_message_is_actionable`: the handler raises `httpx.ConnectError` for config `ollama` → `ProviderError` whose message contains `Cannot reach provider 'ollama'` and `is Ollama running`. For hosted providers the hint is "check your network / base_url".
  - `test_model_not_found_message`: a 404 with body `{"error":{"message":"model \"qwen3:8b\" not found"}}` for `ollama` → the message contains `ollama pull qwen3:8b`.
  - `test_400_not_retried`: one request only, raises `ProviderError`.
  - `test_concurrency_capped`: with `max_concurrency=2`, firing 6 calls whose handler awaits an event records a max in-flight of 2. The async handler goes through `httpx.MockTransport`, which supports async handlers with `AsyncClient`.
  - `test_registry_overrides_from_toml`: a temp `convosim.toml` with `[providers.ollama] model = "llama3.1:8b"` overrides only the model.
  - `test_missing_api_key_env`.
  - `test_cost`: 1M input at $0.05 plus 0.5M output at $0.08 gives `0.09`.
  - `test_fake_provider_json_matches_schema`: `default_fake_responder` output parses with `json.loads` and has every outcome key.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement `base.py`, `fake.py`, `registry.py`.**
- [ ] **Step 4: Implement `OpenAICompatProvider.complete`.**
  - Retry on `openai.RateLimitError`, `openai.InternalServerError`, `openai.APIConnectionError`, `openai.APITimeoutError`.
  - At most 4 attempts in total. Backoff is `min(8, 0.5 * 2**attempt) + random.uniform(0, 0.25)` via `_sleep`.
  - Map the final failure, and any `openai.NotFoundError` or `openai.BadRequestError`, to `ProviderError` with the messages above.
  - Missing `usage` counts as 0 tokens.
- [ ] **Step 5: Run.** Expected: PASS. Then pyright: clean.
- [ ] **Step 6: Commit:** `feat(engine): provider protocol, OpenAI-compatible and fake providers, registry`.

---

### Task 6: Speaker policy and reply cleaning (pure)

**Files:**
- Create: `src/convosim/conversation/__init__.py`, `conversation/speaker.py`, `conversation/cleaning.py`
- Test: `tests/test_speaker_and_cleaning.py`

**Interfaces:**
- Produces, in `speaker.py`:
  - `@dataclass class SpeakerState: rotation: int = 0`
  - `next_speaker(state: SpeakerState, *, protagonist: str, active_counterparts: Sequence[str], last_speaker: str | None, last_text: str) -> str`. It mutates `state.rotation` when it rotates.
- Produces, in `cleaning.py`:
  - `@dataclass(frozen=True) class CleanReply: text: str; ended: bool`
  - `clean_reply(raw: str, *, speaker: str, participants: Sequence[str], end_marker: str = "[END]") -> CleanReply`

Speaker rules, in order (spec §8.2):
1. If `last_speaker is None`, the protagonist speaks.
2. If any active counterpart other than `last_speaker` is named in `last_text` (case-insensitive, word boundary), the one whose name appears **earliest** speaks. Address detection applies to counterparts only.
3. If the last speaker was the protagonist, the next counterpart in rotation speaks (`active_counterparts[state.rotation % len]`, then `rotation += 1`).
4. Otherwise the protagonist speaks.

Join handling (the joiner speaks next) lives in the loop (Task 7), not here.

Cleaning rules, in order:
1. Strip whitespace and surrounding quotes.
2. Remove a leading `"<speaker>:"` / `"**<speaker>**:"` prefix (case-insensitive).
3. Cut the text at the first line that starts with `"<other participant>:"` (or the bold form).
4. If the text contains `end_marker`: `ended=True`, and the text becomes everything before the marker, stripped.
5. Collapse runs of 3+ newlines to 2.

- [ ] **Step 1: Write the failing tests:**
  - `test_first_speaker_is_protagonist`;
  - `test_alternates_with_single_counterpart`;
  - `test_rotates_counterparts` (Alex→Dana, Alex→Priya, Alex→Dana);
  - `test_addressed_counterpart_speaks_next` (Dana says "Priya, can you weigh in?" → Priya);
  - `test_earliest_addressed_wins`;
  - `test_self_mention_ignored`;
  - `test_name_inside_word_not_matched` ("Danae" ≠ "Dana");
  - `test_protagonist_name_not_used_for_addressing`;
  - `test_clean_strips_own_prefix` (`"Dana: Sure."` → `"Sure."`);
  - `test_clean_cuts_other_speaker_lines` (`"Sure.\nAlex: Great!"` → `"Sure."`) — **Review Focus 1**;
  - `test_clean_bold_prefix`;
  - `test_clean_end_marker` (`"Deal. [END]"` → text `"Deal."`, ended True);
  - `test_clean_only_end_marker` (`"[END]"` → text `""`, ended True).
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement both modules.** Pure functions; regexes compiled with `re.escape(name)`.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit:** `feat(engine): rule-based speaker policy and reply cleaning`.

---

### Task 7: Prompt building and the conversation loop

**Files:**
- Create: `src/convosim/conversation/prompts.py`, `conversation/loop.py`
- Test: `tests/test_conversation_loop.py`

**Interfaces:**
- Consumes: `Scenario`, `Persona`, `Strategy` (Task 2); `Turn`, `Usage` (Task 4); `Provider`, `ChatMessage` (Task 5); `SpeakerState`, `next_speaker`, `clean_reply` (Task 6).
- Produces, in `prompts.py`:
  - `build_participant_messages(scenario: Scenario, persona: Persona, *, strategy: Strategy | None, mood: str | None, transcript: Sequence[Turn]) -> list[ChatMessage]`. `strategy` is set only for the protagonist.
  - `build_judge_messages(scenario: Scenario, transcript: Sequence[Turn]) -> list[ChatMessage]`, used by Task 8 and defined here to keep all prompt text in one module.
- Produces, in `loop.py`:
  - `@dataclass class ConversationResult: turns: list[Turn]; usage: Usage; ended_naturally: bool`
  - `async def run_conversation(scenario: Scenario, strategy: Strategy, provider: Provider, *, seed: int, temperature: float = 0.8, on_turn: Callable[[Turn], Awaitable[None]] | None = None, before_call: Callable[[], None] | None = None) -> ConversationResult`. `before_call` is the budget hook from Task 10; it may raise.

**Participant prompt.** One system message, then one user message.
- The system message contains:
  - the situation;
  - "You are {name}, {role}.";
  - the persona's public profile and private brief;
  - "Today: {mood}" (only if a mood is set);
  - each other *active* participant's name, role and public profile;
  - for the protagonist, "Your approach: {strategy.instructions}".
- The system message also states these rules verbatim:
  - "Stay in character. Reply with only your next spoken message, 1–4 sentences."
  - "Do not write lines for anyone else."
  - "If the conversation has reached a natural conclusion (a decision is made or someone leaves), end your message with [END]."
- The user message is: "Conversation so far:\n{Name}: text\n..." (or "(The conversation is about to begin.)"), then "\n\nWrite {name}'s next message."
- System join notes appear as `[{text}]` lines.

**Judge prompt.** The transcript lines are prefixed with `#{index}`.

**Loop algorithm.** Executes on the persona's model (`persona.model` or provider default).

```
rng = random.Random(seed); moods = {p.name: rng.choice(p.moods) if p.moods else None}
active = counterparts with joins_at_turn == 0
spoken = 0; turns = []; state = SpeakerState(); last_speaker=None; last_text=""
for _attempt in range(scenario.limits.max_turns):           # hard bound
    joiners = [c for c in counterparts if c.joins_at_turn == spoken and c not in active]  # only when spoken>0
    if joiners: add to active; append Turn(index=spoken, speaker="system", text=f"{c.name} ({c.role}) joins the conversation."); speaker = joiners[0].name
    else: speaker = next_speaker(...)
    before_call(); completion = await provider.complete(...); usage += ...
    reply = clean_reply(...)
    if reply.text: append Turn(index=spoken, speaker, reply.text); spoken += 1; last_speaker, last_text = speaker, reply.text; await on_turn(turn)
    else: last_speaker = speaker   # empty reply: not recorded, still consumes an attempt
    if reply.ended: return ConversationResult(turns, usage, ended_naturally=True)
return ConversationResult(turns, usage, ended_naturally=False)
```

- [ ] **Step 1: Write the failing tests.** Use `FakeProvider` with scripted responders: a dict from speaker name to a list of replies, detected from "Write {name}'s next message".
  - `test_alternation_and_natural_end`: Alex/Dana alternate and Dana's 3rd reply ends with `[END]`. Expect 6 turns, `ended_naturally=True`, no `[END]` in the text, and 6 provider calls.
  - `test_max_turns_bound`: replies never end, `max_turns=5` → exactly 5 calls, `ended_naturally=False`.
  - `test_joiner_announced_and_speaks_next`: Priya `joins_at_turn=4`. Turns `[4]` is a system note containing "Priya", the next spoken turn is by Priya, and Priya's system prompt lists Dana, but Dana's system prompt before turn 4 does not list Priya.
  - `test_empty_replies_not_recorded`: the responder always returns `""` and `max_turns=4` → 0 turns, 4 calls, and it terminates. **Review Focus 3.**
  - `test_only_end_marker_ends_without_turn`.
  - `test_protagonist_prompt_has_strategy_others_do_not`: inspect `FakeProvider.calls`.
  - `test_persona_model_override_used`.
  - `test_seed_picks_mood_deterministically`: same seed gives the same "Today:" line; differing seeds over 20 values pick at least 2 distinct moods.
  - `test_before_call_exception_propagates`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement `prompts.py` and `loop.py`** per the above.
- [ ] **Step 4: Run.** Expected: PASS. Then pyright: clean.
- [ ] **Step 5: Commit:** `feat(engine): participant prompts and rule-driven conversation loop`.

---

### Task 8: Judge (outcome extraction with bounded repair)

**Files:**
- Create: `src/convosim/analysis/__init__.py`, `analysis/judge.py`
- Test: `tests/test_judge.py`

**Interfaces:**
- Consumes: `build_judge_messages` (Task 7), `validate_outcome_values`, `OutcomeValidationError` (Task 4), `RunAnalysis`, `TurningPoint`, `Usage` (Task 4), `Provider` (Task 5).
- Produces:
  - `judge_schema(scenario: Scenario) -> dict[str, Any]`: JSON Schema. Object with required `outcomes` (an object with one property per outcome; types boolean/number/string-with-enum/string, each also allowing null), `turning_point` (`{turn_index: integer, reason: string}` or null) and `objections` (array of strings, max 5).
  - `@dataclass class JudgeResult: outcome_values: dict[str, bool | float | str | None]; analysis: RunAnalysis; usage: Usage`
  - `class JudgeFailed(RuntimeError)`, which carries `usage: Usage`.
  - `async def judge_run(scenario: Scenario, turns: Sequence[Turn], provider: Provider, *, model: str | None = None, max_repairs: int = 2, before_call: Callable[[], None] | None = None) -> JudgeResult`

Algorithm:
1. At most `1 + max_repairs` calls, at temperature 0.
2. Parse with `json.loads`. On a JSON error or `OutcomeValidationError`, append the assistant reply and a user message `"Your output was invalid: {error}. Return corrected JSON only."`, then retry.
3. If `turning_point.turn_index` is out of the range of spoken turns, set `turning_point` to `None` (don't fail).
4. Truncate objections to 5 and strip them.
5. When the attempts run out, raise `JudgeFailed`.

- [ ] **Step 1: Write the failing tests:**
  - `test_valid_first_try` (1 call);
  - `test_loose_values_coerced` (`"12%"`, `"Raise"`) — **Review Focus 4**;
  - `test_repair_then_success` (first reply is not JSON, second is valid → 2 calls, and the second call's messages contain "Your output was invalid");
  - `test_gives_up_after_two_repairs` (always invalid → `JudgeFailed` after exactly 3 calls, carrying the usage of all 3);
  - `test_out_of_range_turning_point_dropped`;
  - `test_schema_shape` (`judge_schema(minimal_scenario)` has `deal_type` enum `["raise","deferred","refused"]`, and `notes` is `["string","null"]`);
  - `test_json_schema_passed_to_provider`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement `judge.py`.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit:** `feat(engine): judge extraction with bounded repair retries`.

---

### Task 9: Stats and odds report

**Files:**
- Create: `src/convosim/analysis/stats.py`, `analysis/report.py`
- Test: `tests/test_stats_and_report.py`

**Interfaces:**
- Produces, in `stats.py`:
  - `wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]` (`n == 0` gives `(0.0, 1.0)`)
  - `intervals_overlap(a: tuple[float, float], b: tuple[float, float]) -> bool`
  - `class NumericSummary(BaseModel): n: int; median: float; q1: float; q3: float; min: float; max: float; values: list[float]`
  - `summarise_numeric(values: Sequence[float]) -> NumericSummary | None` (empty gives None; uses `statistics.quantiles(n=4, method="inclusive")`; one value gives q1=q3=median=that value)
- Produces, in `report.py`:
  - **`class StrategyReport(BaseModel)`**
    - `strategy: str`, `runs_total: int`, `runs_scored: int`, `successes: int`
    - `success_rate: float | None`, `interval: tuple[float, float]`
    - `numeric: dict[str, NumericSummary]`, `categorical: dict[str, dict[str, int]]` (booleans reported here as `"true"`/`"false"` counts)
    - `top_objections: list[tuple[str, int]]`, `failure_points: list[str]`
    - `status_counts: dict[str, int]`
  - **`class Report(BaseModel)`**
    - `scenario_title: str`, `strategies: list[StrategyReport]` (sorted by `success_rate` descending, None last)
    - `comparison_note: str`, `usage: Usage`, `disclaimer: str = "Results are from simulated conversations, not predictions of real outcomes."`
  - `build_report(scenario: Scenario, runs: Sequence[Run]) -> Report`

Rules:
- **Scored runs** are those with `status == "completed"` and `success is not None`.
- **`top_objections`:** normalise each objection to lowercase with punctuation stripped. Count duplicates using the first original wording seen. Keep the top 5 by count, ties broken alphabetically. (Semantic clustering is M3.)
- **`failure_points`:** `turning_point.reason` from scored runs with `success is False`, up to 5, unique.
- **`comparison_note`**, with fewer than 2 strategies scored → `""`:
  - if the top two strategies' intervals overlap: `"{A} and {B} are not clearly different at this sample size ({nA} vs {nB} scored runs). Run more to separate them."`
  - otherwise: `"{A} clearly outperforms {B} in simulation."`
- **`usage`** is the sum of the runs' usage.

- [ ] **Step 1: Write the failing tests:**
  - `test_wilson_7_of_10`: `pytest.approx((0.39675, 0.89219), abs=1e-4)`.
  - `test_wilson_0_of_10`: `(0.0, 0.27754)` with abs `1e-4`.
  - `test_wilson_n0`: `(0.0, 1.0)`.
  - `test_summarise_numeric`: `[1,2,3,4,5]` gives median 3, q1 2, q3 4.
  - `test_summarise_single`.
  - `test_report_counts_and_sorting`: build Runs by hand. "direct" has 7/10 successes, "soft" 2/10, plus one `extraction_failed` run in "soft". Expect order `[direct, soft]`, soft `runs_total` 11, `runs_scored` 10, `status_counts["extraction_failed"] == 1`.
  - `test_report_numeric_and_categorical`.
  - `test_top_objections_counted_case_insensitively`: "Budget is frozen." ×3 and "budget is frozen" ×1 give `("Budget is frozen.", 4)` first.
  - `test_comparison_note_overlap` (6/10 vs 5/10 → contains "not clearly different").
  - `test_comparison_note_clear` (95/100 vs 10/100 → contains "clearly outperforms").
  - `test_disclaimer_present`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement both modules.** Pure; no I/O, no LLM.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit:** `feat(engine): Wilson intervals and deterministic odds report`.

---

### Task 10: Simulation runner (fan-out, budget, events, caps)

**Files:**
- Create: `src/convosim/simulation.py`
- Test: `tests/test_simulation.py`

**Interfaces:**
- Consumes: `run_conversation` (Task 7), `judge_run`, `JudgeFailed` (Task 8), `evaluate_rule` (Task 3), `build_report`, `Report` (Task 9), `Provider`, `ProviderConfig`, `ProviderError` (Task 5).
- Produces:
  - `RUN_CAPS: dict[str, int] = {"local": 25, "hosted": 100}`, `DEFAULT_RUNS_PER_STRATEGY = 10`
  - **`class Budget`**
    - `__init__(self, *, max_calls: int, max_cost_usd: float | None = None)`
    - `charge_call() -> None` raises `BudgetExceeded` if `calls >= max_calls` or `cost >= max_cost_usd`; otherwise `calls += 1`.
    - `add_cost(usd: float) -> None`
    - Properties `calls`, `cost_usd`.
  - `default_budget(scenario: Scenario, total_runs: int) -> Budget`: `max_calls = total_runs * (scenario.limits.max_turns + 3)`.
  - `class BudgetExceeded(RuntimeError)`
  - **Events** are Pydantic models with `type: Literal[...]`:
    - `RunStarted(run_id, strategy)`
    - `TurnEvent(run_id, turn: Turn)`
    - `RunFinished(run: Run)` (any terminal status)
    - `SimulationFinished(report: Report)`
    - `SimulationEvent = RunStarted | TurnEvent | RunFinished | SimulationFinished`
  - `@dataclass class SimulationResult: runs: list[Run]; report: Report`
  - `async def run_simulation(scenario: Scenario, provider: Provider, *, runs_per_strategy: int = DEFAULT_RUNS_PER_STRATEGY, judge_model: str | None = None, base_seed: int = 0, budget: Budget | None = None, on_event: Callable[[SimulationEvent], Awaitable[None]] | None = None) -> SimulationResult`

Behaviour:
1. **Up-front validation:** `runs_per_strategy` must be ≥1 and ≤ `RUN_CAPS[provider.config.kind]`. Otherwise raise `ValueError` with the message `"runs_per_strategy must be between 1 and {cap} for {kind} provider '{name}'"`.
2. **Runs.** Create runs for each strategy × index, with `id = f"{strategy_slug}-{i:03d}"` and `seed = base_seed + global_index`. Launch all of them in an `asyncio.TaskGroup`; the provider semaphore limits real concurrency.
3. **Each run:**
   - emit `RunStarted`;
   - run the conversation, emitting `TurnEvent`s;
   - if there are no spoken turns → `failed` with `error="empty conversation"` and no judge call;
   - otherwise judge it, then set `success = evaluate_rule(...)` and `status="completed"`.
   - `JudgeFailed` → `extraction_failed` (usage kept).
   - `ProviderError` → `failed` with `error=str(e)`.
   - `BudgetExceeded` → `aborted`.
   - Every call goes through `before_call=budget.charge_call`, and the cost is added from `provider.config.cost(...)`.
   - Record `duration_s` with `time.perf_counter`.
   - Emit `RunFinished`.
   - Exceptions never escape a run task.
4. **After all runs:** `build_report`, emit `SimulationFinished`, and return. The returned runs are in creation order.

- [ ] **Step 1: Write the failing tests**, using `FakeProvider` with `default_fake_responder` unless stated:
  - `test_runs_all_strategies`: 2 strategies × 3 runs → 6 runs; the report has 2 strategies and every run is `completed`.
  - `test_cap_enforced_local`: `runs_per_strategy=26` on a local config raises `ValueError` mentioning `25`; `0` also raises.
  - `test_cap_hosted_allows_100`: only the validation is checked; use `runs_per_strategy=100` with a FakeProvider whose config is `kind="hosted"`, and 1 strategy to keep it fast.
  - `test_budget_aborts_remaining`: `Budget(max_calls=10)` with 3 runs per strategy → some runs `aborted`, total `calls <= 10`, and the function returns normally.
  - `test_provider_error_marks_failed`: the responder raises `ProviderError("boom")` for one specific seed → that run is `failed` with error "boom" and the others are completed.
  - `test_empty_conversation_failed_without_judge`: the participant responder returns `""` → runs are `failed` with "empty conversation", and no call had a `json_schema` (**Review Focus 3**).
  - `test_judge_failure_marks_extraction_failed`.
  - `test_events_order_per_run`: for each run_id, `RunStarted` comes before any `TurnEvent`, which come before `RunFinished`. Exactly one `SimulationFinished`, and it is last.
  - `test_success_computed_from_rule`: the fake judge returns `agreed=true, raise_percent=12`, target 10 → every success is True.
  - `test_seeds_unique_and_deterministic`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement `simulation.py`.**
- [ ] **Step 4: Run.** Expected: PASS. Then run the whole suite: `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit:** `feat(engine): concurrent simulation runner with budget, caps and events`.

---

### Task 11: Salary negotiation template

**Files:**
- Create: `src/convosim/templates/__init__.py`, `templates/salary_negotiation.yaml`
- Test: `tests/test_templates.py`

**Interfaces:**
- Produces:
  - `list_templates() -> list[TemplateInfo]`, where `TemplateInfo(BaseModel)` has `id: str` and `title: str`
  - `load_template(template_id: str) -> Scenario`, which raises `ScenarioError` listing the available ids if the id is unknown
  - Templates are read via `importlib.resources.files("convosim.templates")`.

Template content (spec §11):
- **`id: salary_negotiation`**, title "Ask for a raise".
- **Parameters:**
  - `current_salary` (number, default 70000, unit "GBP", min 10000, max 1000000);
  - `target_raise_percent` (number, default 12, min 1, max 100);
  - `leverage` (text, default "Shipped the payments migration two months early; holds a competing offer at 82,000.").
- **Protagonist "Alex"**, a mid-level software engineer with 2 years at the company. The brief uses `{{current_salary}}`, `{{target_raise_percent}}` and `{{leverage}}`.
- **Counterparts:**
  - **"Dana"**, Engineering Manager, joins at 0. Supportive but budget-constrained; can approve up to 8% alone; wary of precedent. Moods: "calm and generous with time", "rushed between meetings", "stressed about headcount freezes".
  - **"Priya"**, HR Business Partner, `joins_at_turn: 6`. Knows the band for the role tops out about 15% above the current salary; protective of internal equity; can offer a promotion-path review in 6 months. The brief explains that Dana looped her in because the ask may exceed Dana's authority.
- **Strategies:**
  - "Market data first";
  - "Impact first";
  - "Competing offer";
  - "Promotion path".
  - Each has 2–3 sentences of instructions.
- **Outcomes:**
  - `agreement_reached` (boolean);
  - `final_raise_percent` (number);
  - `deal_type` (category: raise, promotion_path, deferred, refused);
  - `relationship_tone` (category: positive, neutral, strained).
- **Success rule:** `all_of: [{outcome: agreement_reached, op: "==", value: true}, {outcome: final_raise_percent, op: ">=", value: {param: target_raise_percent}}]`.
- `limits.max_turns: 12`.

- [ ] **Step 1: Write the failing tests:**
  - `test_list_templates` (contains `salary_negotiation`);
  - `test_load_and_resolve_salary` (`resolve_parameters` with defaults succeeds, no `{{` remains anywhere in the YAML dump, and the dump contains "70000" and "12");
  - `test_unknown_template_error_lists_ids`;
  - `test_salary_runs_end_to_end_with_fake` (`run_simulation` with `FakeProvider`, 2 runs/strategy → a report with 4 strategies).
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Write the YAML and `templates/__init__.py`.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit:** `feat(engine): salary negotiation template`.

---

### Task 12: CLI

**Files:**
- Create: `src/convosim/cli.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: everything above.
- Produces: the Typer `app`, with these commands.
  - **`convosim run [SCENARIO_PATH] [--template ID] [--runs N] [--provider NAME] [--model M] [--judge-model M] [--param key=value]... [--seed INT] [--max-cost USD] [--out PATH] [--config PATH]`**
    - Exactly one of `SCENARIO_PATH` / `--template`.
    - Defaults: `--runs 10`, `--provider ollama`.
    - `--model` overrides the provider default model (`config.model_copy`).
    - Each `--param` is parsed with `parse_param_value`.
  - **`convosim templates list`** and **`convosim templates show ID`** (`show` prints the YAML).
  - **`convosim providers list`** (a table of name, kind, base_url, model, concurrency).
  - **`convosim providers check [NAME]`** sends one tiny completion ("Reply with OK.") and prints ok or the `ProviderError` message.

Behaviour:
- **During `run`:** a Rich `Progress` bar with one task per strategy, advanced on `RunFinished`.
- **Afterwards**, a Rich table per the report:
  - strategy;
  - success rate as `"70% (40–89%)"`;
  - scored/total;
  - a median for each numeric outcome;
  - the top objection.
- Then `comparison_note`, the `disclaimer`, and the usage line `"{calls} calls · {in} in / {out} out tokens · est. ${cost:.4f}"`.
- `--out` writes `{"report": ..., "runs": [...]}` JSON (`model_dump(mode="json")`, UTF-8).
- **Errors:** `ScenarioError`, `ProviderError` and `ValueError` (caps) are printed as one red line `Error: ...` with **exit code 2**. Never show a traceback for these.
- **Before running**, if `provider.kind == "local"`, call `providers check` logic first so an unreachable Ollama fails fast.

- [ ] **Step 1: Write the failing tests** with `typer.testing.CliRunner`:
  - `test_run_template_with_fake`: `run --template salary_negotiation --runs 2 --provider fake` → exit 0; output contains all 4 strategy names, "in simulation" (from the disclaimer, case-insensitive), and "calls".
  - `test_run_writes_json`: with `--out tmp/report.json`, the file parses and has `report.strategies` length 4 and `runs` length 8.
  - `test_bad_param_exit_2`: `--param current_salary=70k` → exit 2, output contains `current_salary` and `number`, and no "Traceback" (**Review Focus 5**).
  - `test_unknown_param_exit_2`.
  - `test_runs_over_cap_exit_2`: `--runs 26 --provider fake` (local) → exit 2, contains `25`.
  - `test_unreachable_ollama_exit_2`: monkeypatch `create_provider` to return a provider whose `complete` raises `ProviderError("Cannot reach provider 'ollama' ... is Ollama running?")` → exit 2, message shown, no traceback (**Review Focus 2**).
  - `test_requires_exactly_one_source`.
  - `test_templates_list_and_show`.
  - `test_providers_list`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement `cli.py`.** Use `asyncio.run` inside commands. Keep the rendering functions (`render_report(report) -> rich.table.Table`) separate from the command functions.
- [ ] **Step 4: Run.** Expected: PASS. Then run `uv run convosim run --template salary_negotiation --runs 2 --provider fake`. Expected: a table renders in the terminal.
- [ ] **Step 5: Commit:** `feat(engine): convosim CLI (run, templates, providers)`.

---

### Task 13: Ollama integration test, README quickstart, final verification

**Files:**
- Create: `tests/test_ollama_integration.py`
- Modify: `README.md` (replace it: product one-liner, status "v1 in progress", quickstart, the "prepare, not predict" note; keep the licence section)

**Interfaces:**
- Consumes: the CLI and `run_simulation`.

- [ ] **Step 1: Write `test_salary_against_ollama`**, marked `@pytest.mark.ollama`:
  - Run `run_simulation(resolve_parameters(load_template("salary_negotiation"), {}), create_provider(load_provider_configs()["ollama"]), runs_per_strategy=1)`.
  - Assert at least 3 of 4 runs are `completed` and each completed run has ≥2 spoken turns and non-None `agreement_reached`.
- [ ] **Step 2: If the user has installed Ollama, run `ollama pull qwen3:8b` then `uv run pytest -m ollama -q`.** Expected: PASS.
  - If Ollama isn't installed, report that to the user and ask whether to install it (`winget install Ollama.Ollama`). Don't install it without approval.
  - If role adherence or JSON reliability is poor, record the observations for the M3 model benchmark. Don't tune prompts beyond fixing outright bugs.
- [ ] **Step 3: Rewrite `README.md`** with these quickstart commands:
  - `uv sync`;
  - `uv run convosim templates list`;
  - `uv run convosim run --template salary_negotiation --provider fake --runs 2` (works with no model);
  - with Ollama: `ollama pull qwen3:8b` then `uv run convosim run --template salary_negotiation --runs 5`;
  - hosted: `set GROQ_API_KEY=...` then `--provider groq --runs 25`.
  - Mention the `convosim.toml` override format, and say the archived v0 lives at tag `v0-sweng-archive`.
- [ ] **Step 4: Full verification:** `uv run ruff check && uv run ruff format --check && uv run pyright && uv run pytest -q`. Expected: all clean and all pass (the ollama test deselected).
- [ ] **Step 5: Commit:** `docs: README quickstart for convosim CLI; add opt-in Ollama integration test`.
