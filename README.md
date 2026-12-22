# convosim

Run your conversation 100 times before you have it once.

convosim is a conversation simulator for high-stakes talks such as asking for a raise, pitching an investor or giving hard feedback. You describe the people involved and a few strategies you could take. The engine plays each strategy out many times with language-model personas, then reports the odds: how often each approach worked, how confident that estimate is, and where conversations tended to go wrong. Any run can be replayed turn by turn.

## Prepare, not predict

Results are labelled "in simulation" on purpose. The personas are model-generated, so the numbers show how a strategy behaves against a plausible counterpart, not what will happen in real life. Use them to find weak spots and rehearse responses. Every report shows its sample size and confidence intervals, and it says so when two strategies are not clearly different.

## Status

This is the first milestone (M1): the simulation engine and a command-line interface. A web app for building scenarios and watching runs live is the next step and is not part of this release.

The original 2025 university project (SwEng Project 22) is archived at the git tag `v0-sweng-archive`.

## Quickstart

Requirements: Python 3.13 and [uv](https://docs.astral.sh/uv/). If `uv` is not on your PATH, prefix each command with `python -m` (for example `python -m uv sync`).

```sh
uv sync
uv run convosim templates list
```

The bundled templates are asking for a raise, telling someone they are being laid off, pitching a seed investor and asking a parent to stop driving.

Run a template with the built-in fake provider. It needs no model and is useful for seeing the output:

```sh
uv run convosim run --template salary_negotiation --provider fake --runs 2
```

### With a local model (Ollama)

Install [Ollama](https://ollama.com), then:

```sh
ollama pull gemma4:e4b-it-qat
uv run convosim run --template salary_negotiation --runs 5
```

Ollama is the default provider, so no flag is needed.

The default model needs about 6 GB of VRAM. `qwen3.5:9b` argues its case harder and reaches firmer endings, but took about 2.7 times as long per call on an RTX 3070. To try it, pull it and add `--model qwen3.5:9b`.

### With a hosted model

Set the provider's API key, then pick the provider. Groq and OpenRouter are built in.

```sh
# bash
export GROQ_API_KEY=...
```

```powershell
# PowerShell
$env:GROQ_API_KEY = "..."
```

```sh
uv run convosim run --template salary_negotiation --provider groq --runs 25
```

Keys are read from the environment and are never written to disk by convosim.

## CLI reference

| Command | Purpose |
| --- | --- |
| `convosim run [SCENARIO_PATH]` | Simulate every strategy of a scenario and print the odds report. |
| `convosim templates list` | List the bundled scenario templates. |
| `convosim templates show ID` | Print a template as YAML, ready to copy and edit. |
| `convosim providers list` | List the configured providers. |
| `convosim providers check [NAME]` | Send one tiny completion to confirm a provider is reachable. |

Options for `convosim run`:

| Option | Description |
| --- | --- |
| `--template ID` | Bundled template to run. Omit it when you pass a scenario file. |
| `--runs N` | Conversations to simulate per strategy. Default 10. |
| `--provider NAME` | Provider to use. Default `ollama`. |
| `--model NAME` | Override the provider's model. |
| `--judge-model NAME` | Model used to judge finished conversations. |
| `--param key=value` | Override a scenario parameter. Repeatable. |
| `--seed N` | Base seed for reproducible runs. Default 0. |
| `--max-cost USD` | Stop making calls after this estimated cost. Needs token prices for the provider. |
| `--out PATH` | Write the report and every run as JSON. |
| `--config PATH` | Provider config file (TOML). |

`convosim run` exits with 0 on success, 1 when no run could be scored (the report still prints, with the most common error per strategy), and 2 for invalid input or an unreachable provider. The usage line shows an estimated cost when the provider has token prices, `free (local)` for unpriced local providers and `cost unknown` for unpriced hosted ones.

To write your own scenario, run `convosim templates show salary_negotiation > my_scenario.yaml`, edit it, and pass the file to `convosim run`.

## Provider configuration

Built-in providers are `ollama`, `groq`, `openrouter` and `fake`. Every real provider is an OpenAI-compatible endpoint. To change a built-in or add your own, create a `convosim.toml` in the working directory, or point to one with `--config` or the `CONVOSIM_CONFIG` environment variable. Each `[providers.<name>]` table is merged over the built-in of the same name.

```toml
[providers.ollama]
model = "llama3.1:8b"

[providers.together]
kind = "hosted"
base_url = "https://api.together.xyz/v1"
model = "meta-llama/Llama-3.1-8B-Instruct-Turbo"
api_key_env = "TOGETHER_API_KEY"
max_concurrency = 8
input_usd_per_mtok = 0.18
output_usd_per_mtok = 0.18
```

The price fields feed the estimated cost shown after a run and the `--max-cost` cap, which is refused for a provider without prices. They default to zero.

`structured_output` controls how the judge asks for JSON. The default, `json_schema`, sends the full schema to the server. Servers that ignore or reject it can use `json_object`, which requests plain JSON mode and describes the shape in the system message instead. Groq and OpenRouter default to `json_object`, Ollama to `json_schema`.

`reasoning_effort` (`none`, `low`, `medium` or `high`) is passed to the server when set. The built-in Ollama provider uses `none`, because reasoning models otherwise spend most of their time on hidden reasoning that never reaches the conversation. Leave it unset for servers that reject the field.

## Development

```sh
uv run ruff check
uv run ruff format --check
uv run pyright
uv run pytest -q
```

Unit tests use a fake provider and never call a model. A test that talks to a real local model is opt-in:

```sh
uv run pytest -m ollama -q
```

The engine lives in `packages/engine`. The design is in `docs/superpowers/specs/2026-12-21-conversation-simulator-design.md`.

## License

This project is licensed under the terms of the [MIT License](LICENSE).
