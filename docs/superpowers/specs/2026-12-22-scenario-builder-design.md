# Scenario builder

Implements goal G3 and section 8.6 of the v1 design. You describe a conversation in your own words, get an editable draft, see where it is weak, and rehearse it.

Status: the engine, the API and the web editor are built. "Review with AI" is not.

## Questions before a draft

A short description gives a generic draft. For "I want a software rotation next" the model has to make up what the manager is like, what they object to and what they worry about, which is most of what the simulation runs on. So the app asks first.

A draft needs five things that only the user can know: what the other side has said against it, what else speaks for the user, how the other person reacts, what may worry them, and the least the user would still be happy with. One call words a question for each, about the people in this description and in its language. The same call copies the words of the description that already tell it. Code checks that those words are really there and then leaves the question out. The question about what else speaks for the user is always asked.

Every answer is optional, and when no reply is usable the draft goes ahead without questions. Answers go to the model together with their questions. Checks on figures, language and what the user would settle for look only at the user's own words, because a question can hold a figure or an offer that they never gave.

The answers are saved with the description. The command line asks with `convosim new --ask`.

### What was a guess

For each person to convince, one yes or no question decides whether the account tells their objection, and another does the same for their worry. What it does not tell is listed in the scenario's `guesses`. The editor marks it, and the report says that the result depends on it. `guesses` holds the texts themselves, so one that is edited stops being a guess without anyone keeping track.

The other person's wants, moods and traits can be made up too and are not marked.

Nothing about the user may be a guess. The same question is asked about every fact on their side, and what the account does not tell is dropped. The form has to quote the user's words for why they want it and for the least they would accept. Code checks the quote and leaves the line out when it is not there.

## How a draft is made

The model fills in a small form instead of writing a whole `Scenario`. Code turns the form into a valid scenario. Small local models are good at the first and unreliable at the second.

| The model writes | Code adds |
|---|---|
| Title and situation | Id, length (20 messages) |
| Every fact in the description | The list of what you can bring up |
| You: name, role, background if you gave one, what you want, why you want it in your own words, what you know privately | An ordinary name if you gave none, and the private brief |
| One to three others: name, role, background, whether they are on your side, what they want, their first objection, the real worry behind it, moods, a level from 1 to 5 for each character trait, whether they join later | The private brief, their limit, `reason` and `worry`, `joins_at_turn`, the range around each trait |
| In a second, small question for each person to convince: the one fact that counts most against their objection | One more point you can bring up, if you told us about it |
| For each fact, two small questions: whether you told us, and what kind of sentence it is | Leaves out what was made up and what is no argument |
| Two or three contrasting approaches | |
| The goal as one checkable statement, whether either of two results would do, and whether it needs the other side to agree | The `goal_met` outcome, its agreement rule and the success rule |
| Two to four ways it could end | The `ending` outcome, plus `relationship_tone`, which every draft gets |

Everyone is written about by name. When the form said "you", the local model gave the other side the user's own goal, which removes the resistance and inflates the odds.

Everyone to convince has two reasons to resist: the objection they say out loud and a worry behind it, which they only hint at until someone asks. Your side is not told what the worry is, and they are not told which words would win them over. Their answer is no until something said in the conversation changes it. They can agree, offer a part or refuse.

Until 2026-12-25 code put the same fact and the same offer in both briefs, and people agreed once they had heard both. That handed every approach the answer. On ten drafts, a pushy approach to stubborn people met the goal in 18 of 20 conversations, as often as any other.

The reason and the worry are fields of their own (`reason`, `worry`), which the editor shows. Code keeps track of how far they have been answered and decides what the person does (v1 design, section 8.2). How open and patient they are sets how much it takes.

The facts are asked for separately, from your own description. As fields of the form they came out in the other person's voice.

The limit is the goal itself: they can agree to that, and to nothing beyond it. Models do not write it, because their limits kept ruling out the goal.

Your side knows what you would settle for, and is told to offer it only after a no. The list of what you can bring up leaves out that fallback, anything that gives away the worry, and every fact that is no argument: how the other person tends to behave, who somebody is, what you want, and why they are against it. That takes a small question for each fact, because told to leave them out the local model did not. If none of your facts is an argument, all of them stay, because they are all there is to talk about. If there are no facts at all, your side is told not to make any up, and a hint asks you to add some.

Someone on your side, such as a partner, gets neither. They back you up.

If you only have news to give, nobody has to agree. The others take it in once an honest reason or something that eases their worry lets them, or they stay upset.

If the goal needs a yes, your side is told to ask for it in plain words.

A draft makes up what the user did not tell about the other person. The editor and the command line both say so, because a made-up fact that nobody replaces makes the odds meaningless.

A draft has no parameters. The user's facts are written into the text, where they can be edited.

The form takes at most three calls, the second and third with the validation error. Each small question takes one, or at most three. After that the user is told that it failed.

## Hints

Hints are pure code. Each names the field it concerns, so that a screen can show it in place. They never block a run.

A draft has every name, the goal and the persuading words in more than one place. Three hints notice when an edit changed one of them and a brief still has the old text.

- An objection or a worry was made up by the draft.
- Nothing speaks for the user yet.
- Someone on the other side has a very short private brief.
- Two approaches are nearly the same.
- There is only one approach, so there is nothing to compare.
- The success rule can be met without anything the judge can check, or an outcome has a vague name.
- Two people share the same brief.
- Nothing about someone on the other side varies between runs.

## Character

A person has more than a brief. They also have four traits, each on a scale from 1 to 5:

| Trait | 1 | 5 |
|---|---|---|
| Warmth | Cold | Warm |
| Patience | Short-tempered | Patient |
| Openness | Set in their ways | Open-minded |
| Directness | Drops hints | Blunt |

A scenario stores a range for each trait, not a level. Every run picks a level inside the range, so you rehearse with several versions of the same person. The same seed always gives the same person. Traits are picked separately from moods: a trait is how someone is, a mood is how their day has been.

Levels 1, 2, 4 and 5 add a sentence to that person's prompt. Level 3 adds nothing, so the brief decides.

In the web app a face shows the levels: the mouth is warmth, the brows patience, the eyes openness, the gaze directness. The editor sets the ranges with two-ended sliders and shows six versions of the person you may meet. The report shows how often the goal was met at each level, and fades levels with fewer than five conversations.

Your own side has traits as well (since 2026-12-24). They were left out at first, because a second source of variation there would have blurred the comparison between approaches. Every approach now meets the same people and is tried by the same versions of you, so it no longer does. Templates and drafts vary your warmth and directness, which are the easiest to change on the day.

## Order of work

1. Engine: draft, hints, `convosim new`. Tested on real descriptions with the local model.
2. API: store scenarios, draft, save, start a simulation from a saved scenario. Simulations already keep a snapshot.
3. Web: a "describe your conversation" box on the home page, then an editor that reuses the set-up page's layout.
4. Later: "Review with AI", which suggests edits. It is the first thing the v1 design says to cut.

## First results (2026-12-22, `gemma4:e4b-it-qat`)

Four descriptions, from one line to a paragraph, each gave a valid draft on the first call. A draft takes about 6 to 8 seconds. Names and amounts were kept, and people named as joining later did.

## Rehearsing the drafts (2026-12-23, `gemma4:e4b-it-qat`)

Drafted people were too stubborn. The same four descriptions were drafted and rehearsed with each version of the form, three or four tries per approach. The numbers are conversations that met their goal, as counted by the judge.

| Version of the form | Lecturer | Client | Flatmate | Leaving medicine |
|---|---|---|---|---|
| First version | 0 of 12 | 0 of 8 | 2 of 8 | 1 of 8 |
| Your side lists what it can offer | | 2 of 6 | 1 of 6 | 0 of 9 |
| The same, asked for each person | | 0 of 6 | | 0 of 9 |
| Asked as spoken words, with a rule for when to agree | | 1 of 9 | | 0 of 6 |
| The same words in both briefs (until 2026-12-25) | 1 of 6 | 7 of 9 | 5 of 6 | 2 of 6 |
| The same, counted by hand | 6 of 6 | 8 of 9 | 6 of 6 | 2 of 6 |

The samples are small, and every row but the last two used new drafts. The size of the change and the endings support it all the same: none of the 36 conversations of the first version finished before the message limit, and 17 of 27 do now.

The last row differs because the judge missed agreements at the time. That is fixed, see "The judge on plain goals" below.

Character changes the result. With the same draft and the same approach, parents who were cold, short-tempered and set in their ways agreed in 3 of 10 conversations (likely 11 to 60 percent). Warm, patient and open-minded ones agreed in 9 of 10 (60 to 98 percent). These are the two extremes. The effect of a single trait has not been measured.

## The judge on plain goals (2026-12-23)

The judge used to undercount. Of the 27 conversations read by hand, 22 met their goal and it counted 15. Its own answer was right each time, and our code overruled it. The code wanted a final proposal and the reply to it, which suits haggling over a figure. A request that is simply granted has neither. The judge now cites the other side's last answer (v1 design, section 8.3).

| Conversations | Right before | Right now | Successes it invented |
|---|---|---|---|
| 16 labelled ones it used to struggle with | 9 | 16 | 0 |
| 26 from six new descriptions | 24 | 24 | 0 |
| 22 about a salary, where nothing changed | 22 | 22 | 0 |

Two readers labelled the 26 without seeing the judge's answers or each other's, and agreed on all of them. The two it misses share one goal, "agrees to fix the heating by Friday or agrees to a rent reduction". The yes comes early, the talk moves on to the other half, and the judge quotes the later message.

Three other wordings were tried on these. Asking for the final answer, or for the message closest to a yes, missed the same two and one more, and invented a success. Saying that either half is enough changed nothing.

Of all these, 33 are labelled cases in `packages/engine/tests/data/judge_goal_cases.json`, and `uv run pytest -m ollama` scores the judge on them.

## Limits that ruled out the goal (2026-12-23)

Six new descriptions met their goal in only 5 of 26 conversations. The drafted limit was often the goal itself, refused: "Robert will not agree to keep the dog inside after 10 PM". The form asked what a person cannot or will not do, and the model wrote their objection there. The objection now has its own field, and the goal is asked for before the people, so that their limits can leave room for it.

New drafts of the same six met the goal in 22 of 28 conversations, and new drafts of the four older descriptions in 11 of 22, as counted by the judge. They range from 1 of 6 to 6 of 6.

Still open:
- Some limits hide a condition that your side cannot meet, such as "will not pay more without a breakdown". The client met the goal in 1 of 6 for this reason.
- Asking for "the furthest this person will go", never a condition, made limits worse. Several were still conditions, and one ruled out the goal (a refund of at most 400 euro when the goal was 640). The wording stayed as it was.

People are told to say their objection before they agree to anything. Over the same ten drafts, 66 of 66 people then gave their reason, as counted by the local model, against 62 of 66 before. The goal was met in 34 of 50 conversations against 33 of 50, so it did not make agreement harder.

## Decided with the owner (2026-12-23)

- The editor shows people, approaches and the goal as plain text. Outcomes, moods and the length sit behind "More".
- People are personas with traits that vary between runs, and they are drawn, not only described.
- A user's own scenario gets the default indigo for now.

## A second round with the drafts (2026-12-25, `gemma4:e4b-it-qat`)

Eight new descriptions, six conversations per approach. Four readers scored all 114 conversations before seeing the judge's verdicts. They agreed on the causes:

- **One line decided everything.** Each person waited for a single scripted sentence. If it fitted they agreed at once (the Christmas shift, 18 of 18). If not, the conversation went in circles.
- **Limits ruled out the goal.** A builder would not go below 22,000 when the goal was 20,000 (0 of 12).
- **The user's best facts were missing**, so their side had one argument and repeated it.
- **A partner on the user's side was played as an opponent**, and a user who gave no name was called "main_person".

Asking for better limits and checking each limit with a question of its own were both tried. Neither was reliable, so code writes the limit now.

Four descriptions that shaped none of this were then drafted and rehearsed, again scored by readers before they saw the judge's verdicts:

| Conversation | Judge | Readers |
|---|---|---|
| Phone at night | 16 of 17 | 17 of 18 |
| Telling a volunteer he can no longer drive | 14 of 18 | 13 of 18 |
| A neighbour's hedge | 5 of 18 | 6 of 18 |
| Gym refund | 0 of 18 | 0 of 18 |

The gym refund failed because the model offered to accept a partial refund on the user's behalf. Offers may no longer give up part of the goal. A new draft of it then met the goal in 18 of 18, so it went from impossible to too easy. That one was counted by the judge only, and the other three were not run again with this last change.

The final version was not run on the first eight descriptions again, so there is no before and after for the same conversations.

Still open:
- How hard a draft is still swings from one to the next, from never to always. One offer that fits too well settles it at once.
- The hardest thing the user mentions can get lost, such as a stepdaughter saying "you're not my dad".

## Checks by code (2026-12-25, `gemma4:e4b-it-qat`)

- **Figures in the goal** have to be in the description, or the form goes back with the reason. Before, a neighbour had to accept 100 euro when half was 200. Amounts written as words are not caught.
- **Every draft has an ending without a deal.** It has a field of its own, because in a list with the other bad endings it was missing in 2 of 12 drafts. If the goal was not met, code keeps the judge from choosing one of the good endings.
- **An English goal for a description in another language** is sent back. Quoted English examples in the form's instructions had turned 3 of 4 German drafts into English. Without them it was 2 of 8, and with the check 0 of 8.
- **Everyone whose yes is needed has to give it** (`said_by`). The judge quotes each of them from their own messages, and code decides. On 15 labelled conversations with two people to convince it is right on all 15, in five runs of five. Without the check it was 12. Three of these were made by cutting a conversation short before the second yes.
- The form asks about each person whether their yes is needed. Asked for a list of names in the goal, the model wrote "Mum and Dad" and then called them Sarah and David.
- **The least you would accept** is only filled in if the description says it. The model has to copy the words, and code checks that they are there. Before, it made up a minimum in both drafts whose description had none. Now it did so in neither, but it left out 3 of 8 that were stated. The user can add it in the editor.

Still open: in German, the goal sometimes takes in the smaller result as well ("repairs the heating or brings a heater"), so a compromise counts as the goal. This happened in both German drafts of the last test and in none of the six English ones.
