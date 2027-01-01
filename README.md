# convosim

Run your conversation 100 times before you have it once.

convosim is a conversation simulator for high-stakes talks such as asking for a raise, pitching an investor or giving hard feedback. You describe the people involved and a few strategies you could take. The engine plays each strategy out many times with language-model personas, then reports the odds: how often each approach worked, how confident that estimate is, and where conversations tended to go wrong. Any run can be replayed turn by turn.

## Prepare, not predict

The people are simulated, so the numbers show how a strategy holds up against a plausible counterpart. Use them to find weak spots and rehearse responses. Every report shows its counts and confidence intervals, and calls one strategy clearly better only when chance hardly explains the lead.

## Status

The simulation engine, the command line and a web app that runs on your own machine all work. In the web app you pick a scenario or describe your own, edit the details, watch the conversations happen and read or replay the results. The other people turn up with a slightly different character each time, and the report shows which version of them you did better with. It opens with a game plan to take into the real conversation: how to open, what they are likely to say, what worked as an answer and how to ask. You can copy or print it.

The original 2025 university project (SwEng Project 22) is kept in the history, at [commit d678ab2](https://github.com/SebastianBuryy/agent-simulation-framework/tree/d678ab2).

## Quickstart

You need [git](https://git-scm.com) and [uv](https://docs.astral.sh/uv/). uv uses your Python if it is 3.13 or later, and downloads one if not. If `uv` is not on your PATH, prefix each command with `python -m` (for example `python -m uv sync`).

```sh
git clone https://github.com/SebastianBuryy/agent-simulation-framework.git
cd agent-simulation-framework
uv sync
uv run convosim templates list
```

The bundled templates are asking for a raise, telling someone they are being laid off, pitching a seed investor, asking a parent to stop driving, asking a friend to pay back a loan and answering a rent increase.

### Web app

Needs [Node.js](https://nodejs.org) 24 or later. Build it once:

```sh
cd apps/web
npm install
npm run build
cd ../..
```

Then start everything with one command and open http://127.0.0.1:8000:

```sh
uv run convosim-web
```

It uses Ollama if it is running (see below). To look around without a model, choose "Demo" as the model. Results are kept in `convosim.db` in the folder you start it from. If another program uses port 8000, set the `CONVOSIM_PORT` environment variable to a free one.

The two earlier designs of the web app are kept as well. Build them once with `npm run build:designs` in `apps/web`, then name one when you start:

```sh
uv run convosim-web --design 1   # the poster design
uv run convosim-web --design 2   # the dashboard design
```

Without `--design` you get the latest, which is the only one still being developed. All of them show the same simulations.

To work on the web app, keep `convosim-web` running, run `npm run dev` in `apps/web` and open http://localhost:5173. `npm run api` regenerates the API client after a change to the API.

When the approaches are too close to call, choose "Run more" in the report. The new conversations join the ones you have. Every approach meets the same people, and the report only calls one better when the difference is larger than chance would explain.

### Demo

The demo is a copy of the web app that anyone can open without a server, a model or a key. It has a front page and one saved simulation for each template, and nothing can be started or changed in it. To see it, in `apps/web`:

```sh
npm run demo:build
npm run demo:serve
```

`npm run demo:save` replaces the saved simulations with the newest finished one for each template from the app on port 8000. Read them before you commit them, because everything in them becomes public. The build in `dist-demo` is plain files, so any static host will do. On Cloudflare Pages, set the root directory to `apps/web`, the build command to `npm run demo:build`, the output directory to `dist-demo` and the environment variable `NODE_VERSION` to 24.

### Command line

Run a template with the built-in fake provider. It needs no model and is useful for seeing the output:

```sh
uv run convosim run --template salary_negotiation --provider fake --runs 2
```

### Your own conversation

Describe it, and a model drafts the people, the approaches and the goal. This needs a real model, such as one from Ollama (see below). The draft makes up facts you did not give, so read it and put in your own before you run it.

In the web app, the box for this is on the home page, below the templates. On the command line:

```sh
uv run convosim new "My flatmate owes me 340 euro and I want it back by the end of January" --out flatmate.yaml
uv run convosim run flatmate.yaml --runs 5
```

### With a local model (Ollama)

Install [Ollama](https://ollama.com), then:

```sh
ollama pull gemma4:e4b-it-qat
uv run convosim run --template salary_negotiation --runs 5
```

Ollama is the default provider, so no flag is needed.

The default model needs about 6 GB of VRAM. `qwen3.5:9b` argues its case harder and reaches firmer endings, but took about 2.7 times as long per call on an RTX 3070. To try it, pull it and add `--model qwen3.5:9b`.

**Make it faster.** On most machines Ollama answers one request at a time, so a second conversation only waits for the first. Set the environment variable `OLLAMA_NUM_PARALLEL` to 4, then restart Ollama and the terminal you use for convosim. Both read it. On Windows:

```powershell
setx OLLAMA_NUM_PARALLEL 4
```

Ollama's documentation covers [macOS and Linux](https://docs.ollama.com/faq#how-do-i-configure-ollama-server). On an RTX 3070, four salary conversations took 43 seconds instead of 69, for about 200 MB more video memory. Eight at once was barely faster than four.

### With a hosted model

Simulations work without a key, on your own computer. For the most convincing people we recommend DeepSeek V4.1 Flash through OpenRouter, which played them best of the five models we compared. A hundred conversations cost about 0.2 to 0.3 dollars. What you write is then sent to OpenRouter, so keep private conversations on the local model.

Set the provider's API key, then pick the provider. OpenRouter and Groq are built in.

```sh
# bash
export OPENROUTER_API_KEY=...
```

```powershell
# PowerShell
$env:OPENROUTER_API_KEY = "..."
```

```sh
uv run convosim run --template salary_negotiation --provider openrouter --runs 25
```

For Groq, set `GROQ_API_KEY` and use `--provider groq`. Its free plan allows too few requests for 25 runs.

Keys are read from the environment and are never written to disk by convosim.

## Privacy

What you write is saved in `convosim.db`, in the folder you start the app from, and the project never receives it. With a local model it stays on your computer. With a hosted model it is sent to the provider you chose, under your own account, so leave out names and details that identify people. Every scenario and report has a Delete button. To delete everything, close the app and delete `convosim.db`, along with any files next to it whose names start the same way.

## CLI reference

Put `uv run` in front of each command, as above.

| Command | Purpose |
| --- | --- |
| `convosim run [SCENARIO_PATH]` | Simulate every strategy of a scenario and print the odds report. |
| `convosim new DESCRIPTION` | Draft a scenario from a description, for you to edit and run. Add `--ask` to answer a few questions first, which makes it far more specific. |
| `convosim templates list` | List the bundled scenario templates. |
| `convosim templates show ID` | Print a template as YAML, ready to copy and edit. |
| `convosim providers list` | List the configured providers. |
| `convosim providers check [NAME]` | Send one tiny completion to confirm a provider is reachable. |

Options for `convosim run`:

| Option | Description |
| --- | --- |
| `--template ID` | Bundled template to run. Omit it when you pass a scenario file. |
| `--runs N` | Conversations to simulate per strategy. Default 10, at most 100. |
| `--provider NAME` | Provider to use. Default `ollama`. |
| `--model NAME` | Override the provider's model. |
| `--judge-model NAME` | Model used to judge finished conversations. |
| `--param key=value` | Override a scenario parameter. Repeatable. |
| `--seed N` | Base seed for reproducible runs. Default 0. |
| `--max-cost USD` | Stop making calls after this estimated cost. Needs token prices for the provider. |
| `--out PATH` | Write the report and every run as JSON. |
| `--config PATH` | Provider config file (TOML). |

`convosim run` exits with 0 on success, 1 when no run could be scored (the report still prints, with the most common error per strategy), 2 for invalid input or an unreachable provider, and 130 when you stop it with Ctrl+C (what finished is still reported and saved). The usage line shows an estimated cost when the provider has token prices, `free (local)` for unpriced local providers and `cost unknown` for unpriced hosted ones.

To write your own scenario, save a template, edit it, and pass the file to `convosim run`:

```sh
# bash
uv run convosim templates show salary_negotiation > my_scenario.yaml
```

```powershell
# PowerShell, where > may save a file that convosim cannot read
uv run convosim templates show salary_negotiation | Out-File -Encoding utf8 my_scenario.yaml
```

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

`structured_output` controls how the judge asks for JSON. The default, `json_schema`, sends the full schema to the server. Servers that ignore or reject it can use `json_object`, which requests plain JSON mode and describes the shape in the system message instead. Groq defaults to `json_object`, OpenRouter and Ollama to `json_schema`.

`reasoning_effort` (`none`, `low`, `medium` or `high`) is passed to the server when set. The built-in Ollama and OpenRouter providers use `none`, because reasoning models otherwise spend most of their time on hidden reasoning that never reaches the conversation. Leave it unset for servers that reject the field.

`max_output_tokens` is the longest answer to ask for. Hosted servers set credit aside for it, so without a limit a small balance runs out as soon as several requests are open. Groq and OpenRouter use 6000, which leaves room for hidden reasoning. Ollama has no limit.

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

For the web app, in `apps/web`:

```sh
npm run lint
npm test
npm run build
npm run demo:build
npm run e2e
```

The last one plays through the built app and the demo in Microsoft Edge. The app gets scripted replies.

The engine lives in `packages/engine`, the API in `apps/api` and the web app in `apps/web`. The design is in `docs/superpowers/specs/2026-12-21-conversation-simulator-design.md`.

## License

This project is licensed under the terms of the [MIT License](LICENSE).
