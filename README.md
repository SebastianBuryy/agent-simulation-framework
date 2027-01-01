# convosim

**Have the hard conversation a hundred times tonight, and once tomorrow.**

convosim plays your difficult conversation out between simulated people who push back, open up or walk away. You describe who is involved and a few ways to approach it. It plays each approach many times, shows which one holds up, and gives you a plan with the words that worked.

### [Try the demo at convosim.pages.dev](https://convosim.pages.dev)

It opens in the browser, with nothing to install.

[![The front page of the demo: one line of light that splits into many, under the words "Have it a hundred times tonight. Once tomorrow."](docs/images/front-page.jpg)](https://convosim.pages.dev)

## What you get

Mia lent her friend Leo 600 pounds and wants it back without losing him. She tried three ways to ask, 22 times each, and met a slightly different Leo every time. Each string below is one of those conversations. The warm ones ended with a plan for all 600 pounds.

![Three rows of 22 strings. Make it easy to pay met the goal in 19 of 22, Drop a hint in 16 and Say it straight in 13.](docs/images/conversations.jpg)

**A report** compares the approaches, and shows what people pushed back on and where it went wrong. Every conversation can be replayed message by message.

![The report, with every conversation as a block, sorted by how it ended.](docs/images/report.jpg)

**A game plan** tells you how to open, what they are likely to say and what worked as an answer. The lines are copied from conversations that went well, and code checks them word for word.

![The game plan, opened at what to answer when Leo is afraid to promise.](docs/images/game-plan.jpg)

Six scenarios are included: asking for a raise, telling someone they are being laid off, pitching an investor, asking a parent to stop driving, getting money back from a friend and answering a rent increase. You can also describe your own in a few sentences.

All 66 of Mia's conversations took about three minutes and $0.11 to play and judge on a hosted model. On your own graphics card they are free.

## How it works

Language models like to agree. Ask one to play a stubborn friend, and a few polite messages win him over. So the model never decides whether someone gives in.

Each time you say something to them:

1. **The model reads it** and answers six yes or no questions, such as whether you answered their reason or pressed them.
2. **Code keeps the score.**
3. **Code picks their move:** object, open up, offer a part, agree or leave.
4. **The model finds the words** for that move.

People differ in how open and how patient they are, and most have a worry they don't mention at first. Good answers earn points, pressure takes them away, and no single message wins anyone over.

This is how often people agreed, out of 20 conversations each:

| | Model decides | Code decides |
| --- | --- | --- |
| Easygoing, listened to | 19 | 20 |
| Easygoing, pushed | 17 | 6 |
| Stubborn, listened to | 18 | 13 |
| Stubborn, pushed | 18 | **1** |

Before, it hardly mattered what you said. Now it does. The conversations were played by DeepSeek V4.1 Flash in scenarios the rules were not tuned on.

A few more decisions behind it:

- **The judge has to quote.** A yes only counts when code finds it in the conversation. The judge agreed with our own labels on 89 of 95 conversations.
- **Statistics are plain code.** An approach is only called clearly better when chance hardly explains the lead.
- **No agent framework.** The conversation loop is ordinary typed Python, and every model answer is checked against a schema.
- **Costs have a ceiling.** Retries are limited, and every simulation has a budget.

The [case study](docs/case-study.md) tells the story behind these choices. [Lessons learned](docs/lessons.md) has all the experiments, including the ones that failed.

## Run it yourself

You need [git](https://git-scm.com), [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org) 24 or later. uv downloads Python if you don't have 3.13 or later.

```sh
git clone https://github.com/SebastianBuryy/agent-simulation-framework.git
cd agent-simulation-framework
uv sync
cd apps/web
npm install
npm run build
cd ../..
uv run convosim-web
```

Then open http://127.0.0.1:8000. To look around without a model, choose "Demo" as the model. If `uv` is not found, put `python -m` in front of it. If port 8000 is taken, set `CONVOSIM_PORT` to another one.

### With a local model (free and private)

Install [Ollama](https://ollama.com) and get the default model, which needs about 6 GB of video memory:

```sh
ollama pull gemma4:e4b-it-qat
```

`qwen3.5:9b` argues its case harder and reaches firmer endings, but took about 2.7 times as long per call on an RTX 3070. To use it on the command line, pull it and add `--model qwen3.5:9b`.

**Make it faster.** On most machines Ollama answers one request at a time, so a second conversation only waits for the first. Set the environment variable `OLLAMA_NUM_PARALLEL` to 4, then restart Ollama and the terminal you use for convosim. Both read it. On Windows:

```powershell
setx OLLAMA_NUM_PARALLEL 4
```

Ollama's documentation covers [macOS and Linux](https://docs.ollama.com/faq#how-do-i-configure-ollama-server). On an RTX 3070, four salary conversations took 43 seconds instead of 69, for about 200 MB more video memory. Eight at once was barely faster than four.

### With a hosted model

For the most convincing people we recommend DeepSeek V4.1 Flash through [OpenRouter](https://openrouter.ai). It costs about 0.2 to 0.3 dollars for a hundred conversations, and what you write is sent to OpenRouter. Set your key before you start the app:

```sh
# bash
export OPENROUTER_API_KEY=...
```

```powershell
# PowerShell
$env:OPENROUTER_API_KEY = "..."
```

Keys are read from the environment, and convosim never writes them to disk. Groq is built in as well, and any other service that speaks the OpenAI API can be added in the [provider settings](docs/reference.md#provider-configuration).

### On the command line

```sh
uv run convosim run --template salary_negotiation --runs 5
uv run convosim new "My flatmate owes me 340 euro and I want it back by the end of January" --out flatmate.yaml
uv run convosim run flatmate.yaml --runs 5
```

The draft makes up facts you did not give, so read it and put in your own before you run it. Without a model, add `--provider fake` to a `run` command to see what the output looks like. All commands and options are in the [reference](docs/reference.md).

## Privacy

What you write is saved in `convosim.db`, in the folder you start the app from, and the project never receives it. With a local model it stays on your computer. With a hosted model it is sent to the provider you chose, under your own account, so leave out names and details that identify people. Every scenario and report has a Delete button. To delete everything, close the app and delete `convosim.db`, along with any files next to it whose names start the same way.

## Development

The repository has three parts:

- `packages/engine`: the conversations, the judge, the statistics and the command line. Python and Pydantic.
- `apps/api`: FastAPI on a single SQLite file, with live updates over server-sent events.
- `apps/web`: React and TypeScript. The API types are generated from the backend.

The [design](docs/superpowers/specs/2026-12-21-conversation-simulator-design.md) explains how they fit together.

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

To work on the web app, keep `convosim-web` running, run `npm run dev` in `apps/web` and open http://localhost:5173. Run `npm run api` after a change to the API.

Two earlier designs of the web app are kept. Build them with `npm run build:designs` in `apps/web`, then start with `uv run convosim-web --design 1` (poster) or `--design 2` (dashboard).

### The demo

The demo is the web app with one saved simulation for each scenario, and no server behind it. In `apps/web`, `npm run demo:build` builds it and `npm run demo:serve` shows it.

`npm run demo:save` replaces the saved simulations with the newest finished one for each template from the app on port 8000. Read them before you commit them, because everything in them becomes public. The build in `dist-demo` is plain files, so any static host will do. On Cloudflare Pages, set the root directory to `apps/web`, the build command to `npm run demo:build`, the output directory to `dist-demo` and the environment variable `NODE_VERSION` to 24.

## History

convosim began in 2025 as a university team project (SwEng Project 22) with a different design. That version is kept at [commit d678ab2](https://github.com/SebastianBuryy/agent-simulation-framework/tree/d678ab2).

## License

[MIT](LICENSE)
