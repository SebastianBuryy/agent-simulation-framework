# CLAUDE.md

Context for working in this repository.

## What this is

A **conversation simulator**: a flight simulator for high-stakes human conversations (raises, layoffs, pitches, hard family conversations, and later multi-stakeholder deals).

**Hook:** "Run your conversation 100 times before you have it once." The user defines personas and several strategies. The engine runs many simulations per strategy and produces an **odds report**: success rates with intervals, the most frequent objections, and where it tends to go wrong. Any run can be replayed.

The authoritative design is `docs/superpowers/specs/2026-12-21-conversation-simulator-design.md`. Read it before any significant work. The scenario builder has its own, `2026-12-22-scenario-builder-design.md`, and so does the game plan that every report opens with, `2026-12-24-game-plan-design.md`, in the same folder.

`docs/lessons.md` records what testing with real models taught us. Read it before changing prompts, the judge or a template, and add to it.

**History:** this began as a 2025 university project (SwEng Project 22, with Quantexa NLP) built on Flask, MongoDB, AutoGen and GPT-4o. That code is being archived under the tag `v0-sweng-archive` and replaced. Don't extend the old `backend/` or `frontend/` code; build in the new layout.

## Product principles (these affect code and copy)

- **Prepare, don't predict.** Never frame results as real-world forecasts. Say once per page that they are simulated, and don't repeat it or hedge every number, because that makes the product look weak. Show counts and, in reports, intervals. Call a lead "clear" only when the statistics support it.
- **Scenario-agnostic engine.** Nothing in the engine may assume salary negotiation or any single scenario. Scenarios are data (YAML/JSON); templates live in `packages/engine/src/convosim/templates/`.
- **Free by default.** Local development must work with Ollama and no paid key. Every provider is an OpenAI-compatible `base_url`.
- **No runaway costs.** Every retry loop is bounded. Each simulation has a budget cap. Never write `while True` around model calls.
- **We own the orchestration.** Use no agent frameworks (no AutoGen, LangGraph, Microsoft Agent Framework, smolagents, CrewAI). Libraries are fine.

## Stack

- **Python 3.13** managed with **uv** (workspace). Pydantic v2, fully async.
  - `packages/engine`: the `convosim` package (engine and Typer CLI). It must not depend on the API or the DB.
  - `apps/api`: FastAPI, SQLAlchemy 2 (async), Alembic. SQLite only. Live updates use SSE.
- **Web** (`apps/web`): React 19, TypeScript (strict), Vite, TanStack Router and Query, Tailwind v4 and shadcn/ui, Motion. The API client is generated from FastAPI's OpenAPI schema; don't hand-write API types.
- **Tests:** pytest (with the engine's `FakeProvider`, never real models, in unit tests), Vitest and Playwright. Integration tests against Ollama are opt-in with `-m ollama`.
- **Lint and types:** Ruff, Pyright (strict on the engine), ESLint/TS strict.

## Conventions

- Keep files small and focused. A component or module over about 300 lines needs a reason.
- Validate every LLM output with Pydantic. Allow at most 2 repair retries, then mark it failed. Never scrape JSON with a regex.
- Stats and aggregation are pure, deterministic functions with unit tests. The LLM is used only for generation, judging and summarising.
- Never store API keys in the DB. They come from env or a local config file.
- Keep the speaker choice rule-based (no LLM call to pick the next speaker); see the design doc §8.2.

## Environment

- The dev machine runs Windows 11 (PowerShell and Git Bash), with an RTX 3070 (8 GB) and 32 GB RAM. Local models are limited to about 8B parameters, and only a few conversations run in parallel locally. Ollama defaults to a concurrency of 2.
- Use forward-slash paths in scripts. Make sure commands work on Windows.

## Git

- **Never** add Claude co-author lines or "Generated with Claude" text to commits or PRs.
- Branch off `main` for feature work.
