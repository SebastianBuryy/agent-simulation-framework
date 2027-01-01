# Landing page: the night before

Status: approved on 2027-01-01, with one change: the conversation plays by itself instead of by scrolling.

## Why

The front page of the demo explains the product but doesn't make anybody want it. It has few animations, no architecture, no "how it works" and no real navbar or footer. Six drafts were made. The first one, "The night before", was chosen because its picture is the product: every string of light is one conversation.

## Goals

- A visitor understands within one screen that you can rehearse a conversation many times before having it once.
- They see two people talk, all 66 results, how the engine decides, how the system is built and what they would leave with.
- The page is memorable enough for a case study.
- It works on a phone, with a keyboard, with a screen reader, with reduced motion and without WebGL.

Not goals: changing the look of the app itself, sign-up, pricing, or a waiting list.

It has failed if it makes a real-world promise, hides the sample size, or stutters on an ordinary laptop.

## The page

One fixed sky sits behind everything. Scrolling moves the time from 23:48 to the next morning, and the navbar shows the clock. The same 66 strings rearrange themselves for each section.

| Section | What you see | What the strings do |
| --- | --- | --- |
| Hero | "Have it a hundred times tonight. Once tomorrow." | Fan out from one point |
| One conversation | Mia asks Leo for her 600 pounds, line by line | One string stays and swings with each message |
| All 66 | Results of the three approaches, with the sample size. Pick a string to read its key line | Sort into three groups, warm or cold by ending |
| How it works | Read, score, move, answer | Form a ring |
| Architecture | Browser, API, engine, models. They open one by one | Calm down behind the layers |
| What it costs | Time, price and model calls for these 66, centred | Fade with the dawn |
| The plan | How to open, and what to say to his two main worries | Gone, the sun is up |
| Conversations | The six saved simulations, each linking to its report | |
| Footer | Links, and that this is simulation and not prediction | |

Two changes from the draft:

1. **The conversation plays like film subtitles.** One line at a time, large, with the speaker's name, above and below the string that draws it. This is the best part of draft 5, and it makes it plain that two people are talking. It starts when it comes into view, and stops when it leaves. It can be paused, played again and moved to any message. It ends when Leo agrees, and a link leads to the full conversation.
2. **Everything that looks clickable works.** "Watch one happen" scrolls to the conversation. The conversations open their saved reports. GitHub, lessons and licence go to the repository.

The headline says "a hundred", the evidence says 66. The page always names 66 next to results.

## Approaches

1. **React sections over one plain WebGL canvas (chosen).** Text is ordinary HTML. The drawing code is moved from the draft into small TypeScript modules. No new dependency, and the draft has shown it is fast enough. It costs some care with shader code.
2. **Three.js with React Three Fiber.** More familiar to other developers, but a large dependency for strings and a sky, and the draft would have to be rewritten.
3. **Ship the draft as a static page outside the app.** Quickest, but its results would be copied by hand, and it would share no routes, tests or types with the demo.

## How it is built

- It replaces the current page in `apps/web/src/pages/landing/`, and like now it appears only in the demo build. Components of the old page that nothing else uses are removed.
- `sky/` holds the drawing: the WebGL helpers, the sky colours by time, the shapes the strings take, and the render loop. It knows nothing about React. One component owns the canvas and passes it the scroll position.
- Each section is its own component. No file should be over about 300 lines.
- The page is loaded separately, so the other pages of the demo don't pay for it.
- **Data:** a script writes one small typed file from `apps/web/demo/data/`, because loading all six saved simulations would cost 3 MB. Every number and quote comes from that file. A test fails when the file no longer matches the saved simulations.

## When something is missing

- **No WebGL, or the context is lost:** the sky becomes a CSS gradient that still follows the time. All text and results stay.
- **Reduced motion:** no drifting strings and no smooth scrolling. The conversation doesn't start by itself, and its messages can be stepped through.
- **Hidden tab:** drawing stops.
- **Slow graphics:** the canvas lowers its resolution when frames take too long.
- **Phone:** pinned sections get shorter, labels stack, and tapping a string does what hovering does.

## Accessibility

Text meets WCAG AA contrast against the sky at every time of night. The canvas is hidden from screen readers, and the 66 results are also given as text. Everything that is played is in the page for screen readers, and not only the visible line. Everything can be reached by keyboard, with a visible focus.

## Tests

- **Vitest:** sky colours by time, the scroll position to section mapping, the string layouts, and that the data file matches the saved simulations.
- **Playwright:** the page loads without errors, the navbar links land on their sections, a conversation opens its report, it works with reduced motion and with WebGL turned off, and nothing scrolls sideways at 390, 1440 and 2496 px.
- **By eye:** screenshots at those three widths.

## Afterwards

README rewrite with new screenshots, then the case study write-up. Both come after this page and are not part of it.

## Changes after the first review (2027-01-01)

- The navbar says Demo, How It Works, Architecture, Action Plan and Conversations. GitHub has an icon, and stands on the colour of the sky with the clock.
- Caveats are gone from the page and lessened in the reports. Instead, a new section shows what the engine was tested on, with figures from `docs/lessons.md`.
- Every step of the loop shows what happens inside and the finding that led to it. Every layer of the architecture lists how it works.
- The three loose figures became a section of their own, where every piece of a line is one conversation, as long as it took.
- In the footer the 66 strings come together in one, and a link leads back to 23:48.
- Links that lead far don't scroll past everything in between. The content fades in at its new place while the sky moves there.
