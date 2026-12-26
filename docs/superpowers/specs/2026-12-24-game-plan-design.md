# Game plan

**Date:** 2026-12-24. **Status:** decided with the owner: a simulation must end in something you can use in the real conversation.

## Why

The report said what happened: how often each approach worked, how conversations ended, what was objected to. It did not say what to do on the day. People do not want "it worked 18 times in 40". They want to walk in knowing how to open, what will be said back and what to answer.

## What it holds

The report opens with the answer (added 2026-12-26). The headline is the approach that did best, and
the text below it says what meeting the goal meant with that approach and how sure its lead is.
"What each approach gets you" shows how the conversations of each approach ended, one block per
conversation, with any result it led to clearly more often than the others
(`analysis/distinctions.py`, with the same strict test as the comparison). The game plan follows as
numbered steps, and the other charts come last. A mood that made no clear difference gets one line.

A plan has to hold together, so its quotes come from the approach it recommends
(`analysis/advice.py`). Another approach is only used where that one has no good quote, and the step
says so. Objections with the same answer become one step. When the key sentence of an answer is not
clear on its own, the sentences before it come along. Only your own traits are reported as having
made a difference, because how easy the other person was is a setting.

For a fair comparison every approach has to ask for the same thing. "Ask a parent to stop driving"
did not at first: only one approach asked him to stop, so only that one ever got him to.

The plan itself can be copied as text or printed on about one page.

| Part | Where it comes from |
|---|---|
| **Open**: the approach that did best, and two first messages from conversations in which it met the goal | Code |
| **Up to four objections**, the most common ones: what they said, what you answered and how they took it | The model picks one exchange, code checks it |
| **Ask for it**: you asking for the goal and getting a yes | The model picks one exchange among those that led up to the agreement the judge cited |
| **What clearly made a difference**: a trait, yours or theirs, whose upper and lower levels had clearly different results | Code, with the same test that compares approaches |
| **Figures**: the range that numbers ended in when the goal was met | Code |

Each part links to its message in the full conversation.

## Rules

- **Nothing is invented.** Code cuts the conversations into exchanges of three messages: theirs, yours, theirs. The model answers with the number of one and copies your sentence that mattered most. Code checks that the sentence is really yours. Only the names of the objections are the model's own words.
- **The reply must have helped.** The person who objected must be the one who reacts. Before the model chooses, each of up to eight exchanges is checked with narrow questions, each a call of its own. Exchanges that fail one are not offered.
- **They must have raised that objection.** A check of its own asks whether the first message voices it. Shared words are not enough: "I accept this, what comes next?" once stood under "Questioning decision rationale".
- **It shows how often.** Each objection says how many conversations it came up in and how many of those still met the goal. Without a usable exchange it says that no good reply turned up.
- **It does not overclaim.** A reply was followed by a softer answer. That does not prove that it caused it. The note on whether the approaches are clearly different stands right above the plan.
- **What helped means depends on the goal.** If the goal needs a yes (an outcome has `without_agreement`), they must have given ground, and not have offered it already. If it does not, as with a layoff, they must have settled and sound calm, and only people who are there from the start count. Then "Ask for it" becomes "Say it": the plainest way the news was given, whatever the reaction, because shock is no sign that it was given badly.
- **It warns when it rests on little.** If even the best approach met the goal in fewer than half of its conversations, the plan says so first.
- **Compromises count, after the goal.** "Settle for less" shows the exchange that led to a compromise the user would accept. A compromise also decides between approaches that met the goal equally often, and provides the opening and the replies where no conversation that met the goal has any. The plan says when nothing met the goal, and how many compromises there were. Before 2026-12-26 it only looked at conversations that met the goal, so a scenario with nothing but compromises got no wording at all.
- **It is bounded.** For each of four objections, the request and the compromise: at most two checks (three for an objection) on each of eight exchanges and one choice with two repairs, so 146 calls, within the simulation's budget. If they fail, the parts made by code still appear, also for older simulations.

## Tried and left out

- **Short advice written by the model.** It mixed up who said what. For the salary conversation it advised "Accept the 8% increase" to someone who had asked for 12, because the other side had offered 8. The copied sentence can be checked, and it is more use on the day.
- **What to avoid.** The model pointed at messages after which things got worse, and the advice contradicted itself: the same sentence was good in one conversation and bad in another. "Where it went wrong" already shows what decided the misses.
- **Letting the model point at single messages.** It matched replies to objections that were made nine messages earlier. Whole exchanges cannot come apart.
- **Long lists to pick from.** The model mostly chose from the end. It now sees at most eight exchanges, those that share the most words with the objection.
- **One plan per approach.** The page has to stay short enough to read before you walk in.
- **Letting the model grade its own choice.** It called nearly everything softer, including "Seriously, can this *actually* be changed?".
- **A summary written freely by the model.** A small model fills it with general advice that has nothing to do with the conversations.

## Known gaps

- **Few people settle during a layoff.** In 15 new conversations, one of the four objections got a reply that passed. The rest say that no good reply turned up.
- **Some late replies get through.** The check caught all six messages in the investor test that offered the meeting, but in the salary test it missed one that offered 15 percent.
- **It cannot repair a scenario.** In a drafted conversation about shared bills, 5 of 18 met the goal and the replies were only fair. The caution says so.
