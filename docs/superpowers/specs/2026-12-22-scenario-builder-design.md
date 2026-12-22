# Scenario builder

Implements goal G3 and section 8.6 of the v1 design. You describe a conversation in your own words, get an editable draft, see where it is weak, and rehearse it.

Status: the engine part is being built first. The screens need the owner's review before they are built.

## How a draft is made

The model fills in a small form instead of writing a whole `Scenario`. Code turns the form into a valid scenario. Small local models are good at the first and unreliable at the second.

| The model writes | Code adds |
|---|---|
| Title and situation | Id, limits |
| You: name, role, background, what you know privately | The private brief |
| One to three others: name, role, background, what they want, their limit, what would change their mind, moods, whether they join later | The private brief, `joins_at_turn` |
| Two or three contrasting approaches | |
| The goal as one checkable statement, and whether it needs the other side to agree | The `goal_met` outcome, its agreement rule and the success rule |
| Two to four ways it could end | The `ending` outcome, plus `relationship_tone`, which every draft gets |

Everyone is written about by name. When the form said "you", the local model gave the other side the user's own goal, which removes the resistance and inflates the odds.

Asking for a want, a limit and something that would change their mind is deliberate. Without a limit everyone agrees at once. Without a way to change their mind nobody ever does. Both make the odds meaningless.

A draft has no parameters. The user's facts are written into the text, where they can be edited.

At most three calls are made, the second and third with the validation error. After that the user is told that it failed.

## Hints

Hints are pure code. Each names the field it concerns, so that a screen can show it in place. They never block a run.

- Someone on the other side has a very short private brief.
- Two approaches are nearly the same.
- There is only one approach, so there is nothing to compare.
- The success rule can be met without anything the judge can check, or an outcome has a vague name.
- Two people share the same brief.

## Order of work

1. Engine: draft, hints, `convosim new`. Tested on real descriptions with the local model.
2. API: store scenarios, draft, save, start a simulation from a saved scenario. Simulations already keep a snapshot.
3. Web: a "describe your conversation" box on the home page, then an editor that reuses the set-up page's layout.
4. Later: "Review with AI", which suggests edits. It is the first thing the v1 design says to cut.

## First results (2026-12-22, `gemma4:e4b-it-qat`)

Four descriptions, from one line to a paragraph, each gave a valid draft on the first call. A draft takes about 6 to 8 seconds. Names and amounts were kept, and people named as joining later did.

Open: the one draft that was rehearsed (a client who adds unpaid work) met its goal in 0 of 6 conversations. Six is too few to say why. Check whether drafted people are too stubborn, by rehearsing several drafts, before building the screens.

## To decide with the owner

- How much the first editor should expose. Suggested: people, approaches and the goal as plain text fields, with outcomes and moods behind "More".
- Which colour a user's own scenario gets. Suggested: the default indigo.
