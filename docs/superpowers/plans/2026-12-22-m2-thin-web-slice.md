# M2: API and web app, thin slice

**Goal:** see the whole product working: pick a scenario, edit it, run it, watch conversations arrive, read the odds, replay a run. It should be good enough to judge whether the project is worth continuing.

The design doc stays the reference. This plan records what M2 includes, and where it differs.

## Screens

### 1. Home
Scenario cards (raise, layoff, investor pitch, parent driving) and a list of recent simulations.

### 2. Set up
- A form generated from the scenario's parameters, such as salary, target raise and leverage.
- The people and strategies, read-only, so you know who you are up against. Private briefs are hidden behind a "show" toggle.
- Runs per strategy, the model, and an estimate of cost and time before you press Run. Hosted models also get a spending cap.

### 3. Live, which becomes the report
```
Ask for a raise                      17 of 40 runs   $0.04   [Stop]
-------------------------------------------------------------------
Impact first       ####----  3 of 5   in simulation, 23-88%
Competing offer    ###-----  2 of 4   in simulation, 15-85%
Market data first  #-------  1 of 4   in simulation, 5-70%
Promotion path     --------  0 of 4   in simulation, 0-49%
-------------------------------------------------------------------
Happening now                    | Finished runs
Dana: I can approve 8% today...  | Impact first #3   Deal, 14%
Alex: I was hoping for...        | Market data #1    No deal
```
When it finishes, the same page adds the comparison note, outcome breakdowns, common objections and where it went wrong. Odds always show the interval, the sample size and "in simulation".

### 4. Replay
A chat-style transcript with the turning point marked and, for a deal, the proposal and acceptance the judge cited.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/templates`, `/templates/{id}` | List and read scenarios |
| GET | `/providers` | Models available, and whether each is ready |
| POST | `/simulations` | Start one: template, parameters, runs, provider, spending cap |
| GET | `/simulations`, `/simulations/{id}` | History, and status with the current report |
| GET | `/simulations/{id}/events` | Live updates over SSE |
| GET | `/simulations/{id}/runs/{run_id}` | One transcript with its analysis |
| POST | `/simulations/{id}/cancel` | Stop, keeping finished runs |

- FastAPI, async SQLAlchemy, Alembic and SQLite. The web client is generated from the OpenAPI schema.
- An event stream starts with a snapshot, so refreshing the page mid-run loses nothing.
- The fake provider runs the entire app with no model, for development and tests.
- API keys come from the environment only. They are never stored or sent to the browser.

## Differences from the design doc

- **One background task per simulation instead of a queue of runs in the database.** The engine already handles concurrency, budgets and failures. After a crash, the simulation is marked interrupted and its finished runs are kept. The queue only matters with several servers.
- **SQLite only.** Postgres and its tests wait until there is something to deploy. Queries stay portable.
- **Hosted models move from M3 into M2**, for better and faster demo runs.
- **Editing is limited to parameters.** Changing people, strategies and outcomes comes with the builder in M3.

## Hosted model costs

OpenRouter list prices on 2026-12-22, applied to token use measured locally on the salary scenario (about 15,200 tokens in and 1,100 out per run). Real use will vary by model and scenario, and hidden reasoning would add to it.

| Model | 40 runs (10 per strategy) | 400 runs (100 per strategy) |
|---|---|---|
| Gemma 4 26B | $0.06 | $0.56 |
| Claude Haiku 5.5 | $0.08 | $0.83 |
| GPT-5.4 mini | $0.65 | $6.50 |
| Claude Sonnet 5.6 | $1.65 | $16.50 |

Every hosted simulation gets a spending cap, $1 by default, enforced by the engine's existing budget.

## Build order

Each step ends in something that can be opened and tried.

1. **API** with the fake provider: start, stream, cancel, history and crash recovery, with tests.
2. **Web app:** home and set-up screens, then a simulation started from the browser.
3. **Live page and report.**
4. **Replay.**
5. **Hosted models:** prices, spending cap, and a side-by-side of two or three models, scored with the labelled judge cases.
6. **One command** to start everything, a browser test of the full journey, and an updated README.

## Not in M2

Accounts, deployment, the scenario builder, grouping of similar objections, dark mode and animated replay.
