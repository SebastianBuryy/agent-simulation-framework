# Landing page implementation plan

**Goal:** Replace the demo's front page with "The night before".

**Architecture:** React sections describe themselves with data attributes. `sky/` reads those and draws one WebGL canvas behind the page. It never imports React. All results come from one generated file.

**Spec:** `docs/superpowers/specs/2027-01-01-landing-page-design.md`

**Execution:** natively, in one session. The owner reviews the finished page.

## Constraints

- No new dependencies. No file over about 300 lines without a reason.
- Results are "in simulation" and always carry their sample size.
- WCAG AA text contrast. Nothing wider than the screen at 390, 1440 and 2496 px.

## Review focus

- Following a navbar link, or opening one directly, must land on the top of its section.
- Going to a report and back must leave neither page with the other's styles.
- The demo must work under a path (`DEMO_BASE`), as on GitHub Pages.
- Without WebGL the 66 results must still be visible.
- The conversation must not play on while it is out of view.

## Tasks

- [x] **1. Data.** `demo/night.ts` exports `nightData(): Night` and writes `src/pages/landing/night.json` (`npm run demo:night`, also run by `demo:save`). `night.ts` exports the `Night` type and `night`. It throws if a quote isn't in a run that met its goal. Test: the file equals `nightData()`, with 66 runs and results 19, 16 and 13 of 22.
- [x] **2. Sky.** `sky/colours.ts`: `skyAt(minute)`, `clockAt(minute)`, `inkAt(minute)`. `sky/progress.ts`: `readPage(tops, height)`, `through(top, height, view)`. `sky/shaders.ts`, `sky/gl.ts`, `sky/painter.ts` (what the GPU needs per string), `sky/startSky.ts`: `startSky(canvas, root): () => void`. Tests: the clock reads 23:48 at 0 and 08:30 at 522, text has 4.5:1 contrast where each section rests, and progress runs from one section to the next.
- [x] **3. Playback.** `subtitles.ts`: `subtitles(messages)` cuts messages into cards of at most about 120 characters, without losing text. `usePlayback.ts`: plays them while in view. Tests: no text is lost, it advances, pauses and stops at the end.
- [x] **4. Sections.** Navbar, hero, conversation, all 66, loop, architecture and cost, plan, conversations, footer, and `landing.css`. The route is lazy, and the old page is removed.
- [x] **5. Browser tests.** Load without errors, navbar links, a report and back, playing and pausing, strings by keyboard, no WebGL, accessibility, no sideways scrolling. Then screenshots at three widths.
