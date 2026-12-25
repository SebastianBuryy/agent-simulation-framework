# Conversation Simulator: v1 Design

**Date:** 2026-12-21
**Status:** Draft for approval
**Working codename:** `convosim` (placeholder; the product name is still undecided and renaming is cheap until launch)

---

## 1. Intent and why

This repo started in April 2025 as a university multi-agent simulation framework (SwEng Project 22, built with Quantexa NLP). It worked, but it was a general demo with no clear problem to solve. It was also tied to paid OpenAI calls and built on AutoGen, which Microsoft has since put into maintenance mode.

We are turning it into a product with a clear purpose:

> **A flight simulator for high-stakes human conversations.**
> Pilots crash hundreds of times in a simulator before they fly. People walk into raises, layoffs, pitches and hard family conversations with zero practice.

**The hook:** *"Run your conversation 100 times before you have it once."*

Existing tools (ChatGPT, and a crowded field of 1-on-1 roleplay apps such as Sparring, NegotiateIt, Scenar, TacTalk and Yoodli) give you a single practice conversation with a single bot. We give you **odds across many runs**: which approach works, where it usually goes wrong, and which objections keep coming up. We also handle **several people at once** (e.g. your manager *and* HR), where nearly all competitors are 1-on-1.

The three supporting features:
1. **Odds, not anecdotes.** Many runs per strategy, measured outcomes, comparison between strategies.
2. **The whole room.** Several personas, each with its own goals and hidden information.
3. **Watch it play out.** Replay any run, with the turning point marked.

**Who it's for:** individuals preparing for personal moments (consumer, built in public) first. Later, professionals and teams such as sales and manager training (B2B, where the revenue is). It's one engine with different scenario packs.

**Personal goal:** a portfolio-grade project the owner would use themselves, with a credible path to a startup.

**Framing rule:** the product prepares you; it does not predict. LLM personas are plausible, not faithful models of real people. All copy and UI must say "in simulation" and must not claim real-world prediction.

## 2. Long-term vision (context only, not v1)

1. Personal prep: "Simulate my raise conversation."
2. Several people at once: "Simulate the meeting with my boss and HR."
3. Business deals: "Simulate the client's buying committee and run my pitch 100 times."
4. Whole organisations: crisis drills (executive team, press, an angry customer).

**Scenario-agnostic from day one.** The engine knows nothing about salaries. A scenario is data. Salary negotiation is just the first polished **template**. Over time, the scenario builder becomes a strong authoring assistant that helps users write better personas and prompts for *any* scenario.

## 3. Goals, non-goals, anti-goals (v1)

### Goals
- G1. A general multi-agent conversation engine we own: no agent framework, works with any OpenAI-compatible model, including **free local models via Ollama**.
- G2. **Strategy comparison:** the user defines 2–4 strategies for "you". The engine runs N simulations per strategy and produces an **odds report**.
- G3. **Scenario builder:** plain-English description → a draft scenario (personas, strategies, outcomes) → editable, with **quality hints** on weak personas and outcomes.
- G4. **Live view:** runs stream into the UI as they finish, and the odds update in real time.
- G5. **Replay:** a turn-by-turn transcript of any run, with the turning point and objections highlighted.
- G6. **Salary negotiation template:** polished and demo-ready, including a second counterpart (HR) to show off the multi-person feature.
- G7. **CLI:** `convosim run scenario.yaml --runs 50` works without the web app. This is the open-source story.
- G8. Production-grade code quality: typed, tested, linted, CI, one-command local setup.

### Non-goals (later phases)
- Live rehearsal where the user types or speaks against the personas.
- User accounts, auth, teams, payments, public hosting.
- Voice/TTS, 3D rendering.
- Supabase integration (it's a likely future host, since it's Postgres).
- A marketing site.
- Users reporting real-world outcomes back (the future data moat).

### Anti-goals (failure even if it "works")
- Presenting simulated odds as real-world predictions.
- Unbounded retries or runaway costs. Every model call path has a hard cap.
- Requiring paid APIs, MongoDB or other heavy infrastructure to try it locally.
- Hard-coding the engine to salary negotiation, or to any single scenario.
- Re-creating the old codebase's sprawl: 1,000+ line components, dead code, duplicated logic.

## 4. Constraints

- **Language:** Python for the engine and API; React and TypeScript for the web app.
- **Cost:** development must be free. The default provider is local Ollama.
- **Dev machine:** Windows 11, RTX 3070 (8 GB VRAM), 32 GB RAM. Local models are limited to roughly 7–8B parameters, and only a few conversations can run in parallel locally. Large batches should use a hosted provider.
- **Inference is the bottleneck.** About 99% of wall-clock time is spent waiting for the model. Performance work means more concurrency and fewer calls, not faster Python.
- **Commits:** no Claude co-author or "Generated with" attribution lines.

## 5. Approaches considered

| | Approach | Trade-off | Verdict |
|---|---|---|---|
| A | Refactor in place (keep Flask, MongoDB, AutoGen, the existing React app) | Fastest to a demo. But it builds on a retired framework, a database queue checked every 5 seconds, and 1,400-line components. | Rejected |
| **B** | **New engine we own, thin FastAPI backend, rebuilt web app, port the good parts** | A few extra weeks up front. A clean foundation for the whole roadmap, and it removes the cost problem at its source. | **Chosen** |
| C | Build on LangGraph or Microsoft Agent Framework | Lots of features out of the box, but tied to their abstractions. Our core loop is simple enough that a framework adds more weight than value. AutoGen lock-in is how we got here. | Rejected |

We use **libraries** (the `openai` SDK, Pydantic, SQLAlchemy) but **no agent frameworks**.

The database is **SQL**: SQLite locally and Postgres in production.
- The data is relational.
- The odds report is aggregation.
- `JSONB` covers the document-shaped data.
- An atomic claim makes a safe job queue.
- SQLite means users install nothing.

MongoDB had no advantage for this data.

## 6. Tech stack

**Engine and API (Python)**
- Python 3.13, `uv` workspace, Pydantic v2 everywhere, fully async.
- The official `openai` SDK pointed at any OpenAI-compatible `base_url`: Ollama, Groq, OpenRouter, Gemini's compatibility endpoint, or a user's own key.
- FastAPI, SQLAlchemy 2.x (async), Alembic for migrations.
- SQLite via `aiosqlite` locally; Postgres via `asyncpg` in production.
- Typer for the CLI, Rich for terminal output.
- Ruff (lint and format), Pyright (strict on the engine package), pytest with pytest-asyncio.

**Web**
- React 19, TypeScript (strict), Vite.
- TanStack Router and TanStack Query.
- An API client generated from FastAPI's OpenAPI schema (e.g. `@hey-api/openapi-ts`), so types are shared end to end.
- Tailwind CSS v4 and shadcn/ui; Motion for transitions.
- Charts: Recharts or visx (builder's call).
- PixiJS v8 for the optional animated replay.
- ESLint and Prettier (or Biome; builder's call), Vitest, Playwright.

**Ops**
- Docker Compose for one-command startup (API + web; Postgres optional).
- GitHub Actions CI: lint, type-check and test for both halves.

## 7. Repository layout

```
/
├── CLAUDE.md
├── README.md                 # rewritten for the new product
├── pyproject.toml            # uv workspace root
├── packages/
│   └── engine/               # `convosim` package: engine + CLI, no web deps
│       ├── src/convosim/
│       │   ├── models/       # Pydantic domain models (Scenario, Persona, ...)
│       │   ├── providers/    # OpenAI-compatible client, rate limiting, fake provider
│       │   ├── conversation/ # turn loop, speaker policy, termination
│       │   ├── analysis/     # outcome extraction, report aggregation, stats
│       │   ├── builder/      # plain-English → scenario draft, quality hints
│       │   ├── templates/    # built-in scenario templates (salary.yaml)
│       │   └── cli.py
│       └── tests/
├── apps/
│   ├── api/                  # FastAPI app, DB, job runner, SSE
│   │   ├── src/convosim_api/
│   │   ├── migrations/
│   │   └── tests/
│   └── web/                  # React + Vite app
├── docs/superpowers/specs/
└── docker-compose.yml
```

The engine must not depend on the API or the DB. The API depends on the engine.

## 8. Engine design

### 8.1 Domain model (Pydantic)

- **Scenario**
  - `id`, `title`, `situation` (shared context all personas see)
  - `parameters: list[Parameter]`
  - `protagonist` (the Persona who stands in for the user)
  - `counterparts: list[Persona]` (1–5)
  - `strategies: list[Strategy]` (1–4)
  - `outcomes: list[OutcomeSpec]`
  - `success_rule` (scenario-level, may span several outcomes)
  - `limits` (max turns, default 12; see §14)
- **Parameter** *(my call, from the builder check)*
  - `name`, `label`
  - `type`: `number | text | choice`
  - `default`, optional `unit`, `min`, `max`, `choices`
  - Parameters are the user-editable knobs of a scenario (e.g. `current_salary`, `target_raise_percent`). The editor renders them as a form.
  - Their values are substituted into `situation`, briefs and strategy instructions as `{{name}}` before a simulation starts. The resolved snapshot is what's stored.
  - So a "template" is a scenario whose main editing surface is its parameter form; all other fields stay editable for power users.
- **Persona**
  - `name`, `role`
  - `public_profile` (what others know about them)
  - `private_brief` (goals, constraints, hidden info, temperament; seen only by this persona)
  - `joins_at_turn` (default 0; lets HR join mid-conversation)
  - `model` (optional per-persona model override)
- **Strategy**
  - `name`, `instructions` (how the protagonist approaches the conversation)
- **OutcomeSpec**
  - `name`, `description`
  - `type`: `boolean | number | category | text`
  - optional `min` and `max` for numbers, so a value in the wrong unit is sent back to the judge
  - optional `without_agreement` (see §8.3)
- **SuccessRule** *(my call)*
  - A structured rule object, not a string parser: `all_of` / `any_of` lists of comparisons `{outcome, op, value}`.
  - `op` ∈ `== != >= <= > < in`.
  - `value` may reference a parameter as `{"param": "target_raise_percent"}`.
  - The UI renders it as a small rule builder. `text` outcomes cannot be used in rules.
- **Run**
  - `strategy`, `seed`, `turns: list[Turn]`, `outcome_values`
  - `analysis` (turning point, objections)
  - `status`, `usage` (tokens, cost estimate, latency)
- **Turn**: `index`, `speaker`, `text`.

Scenarios are serialisable to and from YAML. This is the CLI and template format, and it is versioned with a `schema_version` field.

### 8.2 Conversation loop

Each participant is a model call. Its context is:
- the shared situation;
- its own profile and private brief;
- the public profiles of the others;
- the transcript so far;
- for the protagonist only, the strategy instructions.

Someone with `decides_first` settles where they stand before each message: the best thing they have heard, whether it answers the reason they gave, whether it eases their real worry, their answer, and only then the message. It is one call with a form, and only the message is said. Without it, models let the polite next line decide, and people gave in just to end an argument. Drafts set it for everyone who has to be convinced. The templates do not use it, because their odds were tuned without it.

There is **no LLM speaker selection** (the old design used one, which roughly doubled cost). The next speaker is chosen by rule:
1. If the last message directly addresses an active participant by name, they speak next. If it names several, whoever is asked last does: "Mum, I see. Dad, will you agree?" is for Dad.
2. Otherwise, alternate protagonist ↔ counterparts, rotating among counterparts in order.
3. Participants with `joins_at_turn > current turn` are inactive; a system note announces their arrival when they join.

**Termination:** the conversation ends when either of these happens.
- `max_turns` is reached.
- Two people want to end, or one person says so twice running. They signal it with the end marker `[CONVERSATION OVER]` (stripped from the text). One marker is not enough, because small models add it to messages that still expect an answer.

Near the turn limit, personas are told that time is short. The last message has to accept or refuse what is on the table, and it goes to the protagonist if a counterpart spoke before it. Counterparts get at most two turns in a row (one more if someone joins at that point), so they cannot talk past the protagonist. Each run records whether it ended naturally.

**Diversity across runs:** each run gets a seed. Temperature defaults to about 0.8. The seed is used to vary counterpart mood within the bounds of the brief (e.g. a "today you are slightly more stressed than usual" line chosen from a small persona-defined list, if one is provided). It also picks a level for each character trait the persona has a range for, see "Character" in `2026-12-22-scenario-builder-design.md`. Exact reproducibility is *not* guaranteed with remote providers, and the docs say so.

### 8.3 Outcome extraction and analysis

After a run ends, a single **judge** call receives the transcript and the outcome schema. It returns structured output (JSON Schema via `response_format`, validated by Pydantic) containing:
- each outcome value;
- `turning_point` (turn index plus a one-line reason);
- `objections` (a short list of objections the counterparts raised).

**Agreements need evidence.** Judges tend to report an open offer as a deal. An outcome can therefore declare `without_agreement`, the values it may take when nothing was agreed. The judge then has to show where the agreement is, and what it cites depends on what was agreed:
- **A figure** (one of these outcomes is a number): the final proposal, the kind of reply it got and the words of that reply. Code checks the quote, the order and that the two speakers are on opposite sides, and decides whether there is an agreement.
- **A plain yes** (a request, a date, a decision): the other side's last answer and its words. The judge decides whether that was a yes, and code checks that someone on the other side said those words.

Without a valid acceptance, each such outcome falls back to its first `without_agreement` value.

**Code does the arithmetic.** Small models miscalculate percentages. A number outcome can set `percent_above` to a parameter, such as the current salary. The judge then copies the agreed figure and says whether it is a percentage, a new total or an increase, and code works out the percentage. If both an amount and a percentage were agreed, the amount counts.

Failure handling:
- On validation failure: **at most 2 repair retries** (the validation error is fed back to the model).
- If it still fails, the run is marked `extraction_failed`, excluded from the stats, and counted and shown in the report.
- The judge model can be configured separately from the persona models.

### 8.4 Odds report

For each strategy:
- **Success rate** on the primary outcome, with a **Wilson 95% interval** and the sample size always shown.
- **Compromises:** a scenario can say what the least is that you would accept (`compromise`: a sentence for your side and a rule for scoring). A conversation that misses the goal but reaches this counts as a compromise. It is shown next to the success rate and never added to it.
- For numeric outcomes: median, interquartile range, and the distribution.
- For category outcomes: frequency of each category.
- **Top objections:** one summarisation call clusters all per-run objection lists into a ranked list with frequencies.
- **Where it goes wrong:** turning-point reasons from the failed runs, summarised the same way.
- A **comparison view** ranks the strategies. When the best is not clearly different from the next, it must say so plainly ("not clearly different at this sample size").
  - The test is Newcombe's interval for the difference, not whether two intervals overlap. It is stricter with more strategies, and strict enough to look again after adding runs.
  - Run 1 of every strategy meets the same moods and traits, and so does run 2.
- **Run more:** an ended simulation can be brought up to a higher number of runs per strategy, with its own snapshot and model. Runs that failed or were aborted are played again. Runs that the judge could not score are kept, because repeating them would favour the easy ones.

The aggregation is pure code and deterministic. Only the clustering and summaries use the LLM.

### 8.5 Providers, concurrency, cost

- A `Provider` config has: `name`, `kind` (`local | hosted`), `base_url`, `api_key_env`, default `model`, `max_concurrency`, optional per-token prices.
- Every provider has an `asyncio.Semaphore` capping its concurrency. Defaults: Ollama 2, or `OLLAMA_NUM_PARALLEL` if that is set, and hosted providers 8.
- On 429 or 5xx: exponential backoff with jitter, at most 4 attempts, then the run fails with a clear error. **No unbounded loops anywhere.**
- If a busy server names a wait (`Retry-After`), that wait is used instead: at most 10 times per request and 60 seconds each. A timeout is tried twice. A local server that was never started fails at once.
- A simulation gives up when the model stops working: after 2 failures in a row with no reply for 30 seconds, or 10 in a row without a result for 60 seconds. The conversations that finished are kept, the rest are aborted, and the reason is saved and shown.
- Token usage is recorded for every call. The estimated cost appears in the report and in the CLI output.
- A `FakeProvider` with scripted responses is used by all unit tests.
- A per-simulation **budget cap** (max calls, or estimated cost) aborts the remaining runs once exceeded.

### 8.6 Scenario builder

- **Draft:** one structured-output call turns a plain-English description into a full `Scenario` draft: personas with private briefs, 2–3 contrasting strategies, and outcomes with a primary success rule. This replaces the old `gen_config` route.
- **Quality hints**, in two layers:
  1. **Deterministic lint rules:**
     - a private brief with no goal or constraint;
     - a primary outcome with no success rule;
     - a vague outcome name ("result", "outcome");
     - strategies that are near-duplicates (string similarity);
     - a persona with no reason to resist (everyone agrees immediately).
  2. **LLM critique, on demand:** "Review this scenario" returns specific suggestions, each anchored to a field, that the user can apply with one click.
- Templates live as YAML in the engine package and are exposed by both the CLI and the API.

### 8.7 CLI

The CLI uses the engine directly. It does not need the API.

```
convosim run salary.yaml --runs 50 --provider ollama [--out report.json]
convosim new "I want to ask my manager for a 15% raise; she'll loop in HR"   # writes a draft YAML
convosim templates list | show <name>
convosim providers check
```

It shows live progress in the terminal (Rich) and prints the odds report at the end.

## 9. API design

FastAPI, async. The API holds no LLM logic of its own; it calls the engine.

| Method | Path | Purpose |
|---|---|---|
| GET | `/templates` | List built-in templates |
| POST | `/scenarios/draft` | Description → scenario draft |
| POST | `/scenarios/lint` | Deterministic quality hints |
| POST | `/scenarios/critique` | LLM critique |
| CRUD | `/scenarios` | Saved scenarios |
| POST | `/simulations` | Start: `{scenario_id, runs_per_strategy, provider}` |
| GET | `/simulations/{id}` | Status + current report |
| GET | `/simulations/{id}/events` | **SSE stream**: `run_started`, `turn`, `run_completed`, `run_failed`, `report_updated`, `finished` |
| GET | `/simulations/{id}/runs/{run_id}` | Full transcript + analysis |
| POST | `/simulations/{id}/cancel` | Cancel the remaining runs |
| GET, POST | `/simulations/{id}/more` | Estimate or start adding runs to an ended simulation |
| GET | `/providers` | Configured providers and their health |

### Job execution (v1)

- An in-process async worker pool, started with the API's lifespan.
- Runs are rows with `status = queued`. Workers claim them with an atomic `UPDATE ... WHERE status='queued' ... RETURNING`, which works on both SQLite ≥ 3.35 and Postgres.
- On startup, runs stuck in `running` from a crashed process are reset to `queued`.
- A separate worker process or service is a later concern; the claim design already allows it.

### Persistence

Tables:
- `scenarios`: the definition as JSON plus indexed columns.
- `simulations`: status, config snapshot, budget.
- `runs`: strategy, status, outcome values as JSON, analysis as JSON, usage.
- `turns`.
- `reports`: a cached aggregate.

Rules:
- A simulation stores a **snapshot** of the scenario, so later edits don't corrupt old results.
- Deletes cascade.
- API keys are **never** stored in the DB. They come from env or a local config file.

**Auth:** none in v1. It's a single-user local app; the API binds to localhost by default.

## 10. Web app

**Pages**
1. **Home:** a "describe your conversation" box, plus template cards (salary first).
2. **Scenario editor:**
   - personas as cards (public profile, private brief, join turn);
   - strategies;
   - outcomes and the success rule;
   - quality hints shown inline next to the field they concern;
   - a "Review with AI" button;
   - a runs-per-strategy slider with an estimated cost and time.
3. **Simulation (live):** strategy columns fill as runs finish, odds tick up with intervals, and a live transcript ticker. When it finishes, this becomes the **report**:
   - the strategy comparison;
   - outcome distributions;
   - top objections;
   - "where it goes wrong";
   - links to the best and worst runs.
4. **Replay:** a chat-style transcript with the turning point highlighted and objections tagged. An optional animated PixiJS view, ported from the old renderer, is a **stretch goal** for v1.
5. **Library:** past scenarios and simulations.

**Quality bar**
- Responsive down to tablet.
- Keyboard accessible.
- Optimistic UI and skeleton states.
- No layout shift as data streams in.
- Dark and light themes.
- Components small and focused; no file over about 300 lines without good reason.

## 11. Salary negotiation template (G6)

- **Situation:** a mid-level software engineer, two years at a company, asks their manager for a raise during a scheduled 1:1. The company has a fixed budget cycle.
- **Protagonist:** "You". The user can edit the current salary, the target and their leverage points.
- **Counterparts:**
  - *Manager (Dana)*: supportive but budget-constrained. Can approve up to 8% alone. Wary of setting a precedent.
  - *HR Business Partner (Priya)*: joins around turn 6 if the ask exceeds the manager's authority. Knows the salary bands; protective of internal equity.
- **Strategies:**
  1. Lead with market data.
  2. Lead with impact and achievements.
  3. Mention a competing offer.
  4. Ask for a promotion path instead of an immediate raise.
- **Outcomes:**
  - `agreement_reached` (boolean);
  - `final_raise_percent` (number);
  - `deal_type` (category: raise / promotion_path / deferred / refused);
  - `relationship_tone` (category: positive / neutral / strained).
- **Parameters:**
  - `current_salary` (number, default 70000, GBP);
  - `target_raise_percent` (number, default 12);
  - `leverage` (text, e.g. "shipped the payments migration; one competing offer at 82k").
- **Success rule:** `all_of: [agreement_reached == true, final_raise_percent >= {param: target_raise_percent}]`.

The persona names are placeholders; the builder may change them.

## 12. Testing and quality

- **Engine:**
  - unit tests with `FakeProvider` covering the speaker policy, termination, joining mid-conversation, extraction retries, budget caps, and the Wilson intervals and aggregation (pure functions);
  - one opt-in integration test (`-m ollama`) that runs the salary template end to end against local Ollama.
- **API:** pytest with httpx `AsyncClient` against SQLite; an SSE stream test; a restart/requeue test.
- **Web:** Vitest for logic and hooks; a Playwright smoke test (template → run with the fake provider → report renders).
- **Fake mode:** the API supports `CONVOSIM_PROVIDER=fake`, so the whole UI can be developed and tested with no model at all.
- **CI:** Ruff, Pyright, pytest, ESLint, `tsc`, Vitest and Playwright (fake provider) on every PR.
- **Postgres** *(my call)*: v1 is "Postgres-ready and tested", not deployed.
  - CI runs the API test suite against both SQLite and a Postgres service container.
  - Alembic migrations run on both.
  - One test runs concurrent claims on Postgres to prove no run is claimed twice.

## 13. Migration from the old code

1. Tag the current `main` as `v0-sweng-archive`. History is preserved.
2. Remove from `main`:
   - `backend/`, `frontend/`, `research/`, `library_code/`;
   - `prefect.yaml`, `.prefectignore`, `.gitlab-ci.yml`;
   - the old `.vscode/launch.json`.
3. Reuse **ideas, not code**:
   - the prompt wording from `gen_config.py` (as input to the builder prompt);
   - the outcome-variable concept;
   - the sprite assets in `frontend/renderer/sprites` and `frontend/public` (copied into `apps/web` only if the PixiJS stretch goal is done).
4. Rewrite the README for the new product. Keep the MIT licence.
5. The owner should check any IP terms from the Quantexa or university collaboration before commercial use. This is not a code task.

## 14. Run volumes, providers and build order (owner decisions)

### Run volumes and providers
- Default **10 runs per strategy**, `max_turns` 12.
- Cap: **100 per strategy**, enforced by the engine and the API. Local providers were capped at 25 until 2026-12-24, which was too few to tell approaches apart.
- Development and everyday runs use **local Ollama**.
- The flagship demo and large trial runs use a **free hosted tier** (e.g. Groq or OpenRouter) with the owner's key.
- Cost must stay trivial. The estimated cost is shown before every run, the per-simulation budget cap is on by default, and the docs recommend setting a spend limit in the provider dashboard.

### Build order: thin slice first, engine at full quality
The first milestone is thin in **features**, not in **quality**. The engine code written in it is final-standard: typed, tested, bounded retries.

1. **M1 – Engine core + CLI.**
   - Domain models, parameters, provider layer (Ollama + fake), conversation loop, judge extraction, success rules, deterministic stats, and the salary template.
   - `convosim run` works end to end locally.
2. **M2 – Thin end-to-end slice.**
   - API (scenarios, simulations, SSE, job claim, SQLite + Postgres).
   - A minimal web app: pick the salary template → edit parameters → run → live odds → a basic report → a plain transcript view.
3. **M3 – Depth.**
   - Scenario builder (draft + lint hints), full report (distributions, objection clustering, "where it goes wrong"), replay with turning point, hosted providers and caps.
4. **M4 – Polish.**
   - Visual design pass, themes, accessibility, Playwright coverage, Docker Compose, README.
   - Stretch goals: LLM critique with one-click apply, then the animated PixiJS replay.

If time runs short, cut in this order: the LLM critique, then objection clustering, then the PixiJS replay.

## 15. Left to the builder

- Exact default local model (benchmark 2–3 roughly 8B instruct models on the salary template for role adherence and JSON reliability), plus prompt wording.
- Chart library, ESLint+Prettier versus Biome, and exact component structure.
- Whether `turn` SSE events carry the full text or deltas.
- Visual design details, within the quality bar above.

## 16. Open (owner decisions, not blocking v1)

- Product name and domain.
- Whether to open-source the engine at launch.
- Monetisation model: pay-per-scenario for consumers, seats for teams. This is a post-v1 decision.
