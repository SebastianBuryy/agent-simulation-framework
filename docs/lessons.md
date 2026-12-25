# What we learned while testing

Findings that the code alone does not explain. Add to this when a test with a real model surprises us.

## Small local models

- **They take the easy way out.** When the judge was allowed to answer null for the agreed raise, `gemma4:e4b-it-qat` did so even when a raise was plainly agreed, and accuracy on the labelled cases fell from 22 of 22 to 13. Making the figure required, with 0 percent for no raise, brought it back. Do not offer null in a schema unless code can tell a wrong null from a right one.
- **They get percentages wrong.** £77,600 on £70,000 was reported as 11.71 percent. It is 10.86. Ask for the figure as it was said and calculate in code (`percent_above`).
- **They report open offers as deals.** The judge must cite the acceptance, and code checks the citation. See section 8.3 of the v1 design.
- **They do not read schema descriptions.** Ollama uses the schema only to constrain the reply. Rewriting the field descriptions of the draft form changed nothing until they were also put in the prompt (`builder/form.py`, `field_guide`).
- **They fill forms well and design structures badly.** Ask for the parts that need imagination and assemble the rest in code, as the scenario builder does.
- **"You" confuses them when several people are involved.** Asked to write to each person as "you", the model gave the other side the user's own goal. Use names.
- **They fill fields in order.** Put the evidence before the verdict in a schema. Ask what would persuade someone after asking what that person needs, not before.
- **They put an answer where it nearly fits.** The form had a limit but no field for the objection, so the objection became the limit and ruled out the goal. Give each thing its own field.
- **They point at evidence instead of giving it.** Asked what the user could bring up, the model wrote "Alex can provide market research showing the average starting salaries", without a salary. Nobody may invent facts during a conversation, so Alex could not answer when asked for one. Asking for the words Alex would say out loud gets the figures (`main_person_tells_them` in `builder/form.py`).
- **Check what the model gets right before writing a rule around it.** The judge missed 7 of 22 met goals in drafted scenarios. Each time its own answer was right, and a rule made for haggling over a salary overruled it, because a request that is simply granted has no final proposal. For a plain yes it now cites the other side's last answer. It is right on all 16 labelled conversations instead of 9.
- **What the judge quotes sways its verdict.** Asked for the other side's last answer, it sometimes quotes small talk after a yes and then reports no agreement (2 of 26 new conversations). Asked for the message closest to a yes, it invents a success instead, which is worse. The numbers are in the scenario builder design, under "The judge on plain goals".
- **"I'll consider it" was counted as a yes.** In 75 conversations of the driving template, three AI readers who did not see the judge's answers found 15 clear misses among its 56 successes. "I might have a look" and "get me a list" passed as a commitment, although the prompt said that thinking about it is not a yes. Naming these phrases in the prompt fixed it. On the 38 clear cases used to choose the wording it went from 30 to 36 right, and on 21 others from 14 to 21, with no invented success. It can now miss a weary yes (2 of 38). Conversations that the readers called unclear (16 of 75) are left out of these figures. Twelve are now labelled cases.
- **A check that helps one goal can hurt another.** Making the judge quote each person stops one yes from counting for a whole group. For the layoff goal, where Jordan asks about the pay while still upset, the same check was right on 12 of 23 conversations against 18 without it. Better wording brought it to 17. The layoff template does not use it.
- **The same judge call can give different answers.** At temperature 0, one borderline conversation was scored both ways in two runs. Compare judge versions on many cases, not on one.
- **Let them pick and copy, not write.** For the game plan, the model chooses one of at most eight numbered exchanges and copies your key sentence. Written as advice, the same choice went wrong unnoticed: "Accept the 8% increase", when 8 was the other side's offer. As a copy, code can tell. In 10 picks from real conversations it copied the wrong person's words twice, was told so and got both right on the second try.
- **Do not let the model grade its own pick.** Choosing an exchange and rating the reaction in one reply, it recommended lines that had made someone angrier. Asked about each exchange separately, it rejected all three bad layoff lines. It is strict: on 16 exchanges labelled by one reader it got 11 right, turning down 4 of 12 good ones and letting one bad one through. That is fine for a filter with several candidates, not for a score.
- **Ask narrow questions, one at a time.** To find replies that settled someone after bad news, one question that also covered anger and who was speaking let through sarcasm and refusals. A short question about the change and a separate one about the tone of the last message passed the right two of 31 exchanges with the person who got the news. Asking who a speaker is failed every time (it called everyone the one who gives the news), so code decides that.
- **Judge prompts need labelled cases.** Every judge change must be run against `judge_cases.json` (salary) and `judge_goal_cases.json` (drafted scenarios) in `packages/engine/tests/data` with `uv run pytest -m ollama`. Unit tests passed on the version that scored 13 of 22. The prompt was tuned on these same cases, so 22 of 22 is not an estimate of accuracy on new conversations. New failures should be added as cases.
- **Use what they find, not how they phrase it.** Asked for a fact, an offer and then a sentence with each, the model found "I would pay half, about 200 euro" and wrote "I just want a solution that suits us both". The sentences are gone and the brief uses the fact and the offer.
- **Give each question one speaker.** In a form about the photographer, the model wrote the photographer's excuses as the client's lines, in three of four drafts. Asked in a separate question that names the speaker, it no longer did.
- **Do not ask them for a limit.** Three wordings and a separate check still let through limits that ruled out the goal. Whatever has one right answer belongs in code.
- **Put a language instruction last, after the user's text.** Anywhere earlier, English examples turned a Spanish draft into English in some tries.

## Speed (RTX 3070, `gemma4:e4b-it-qat`)

- **Ollama answers one request at a time unless told otherwise.** Two conversations at once only took turns. With `OLLAMA_NUM_PARALLEL=4` and four at once, output went from 58 to 103 tokens a second. Eight at once gave 112. We read the same variable, so one setting is enough.
- **Most of each prompt is read twice, and it hardly matters.** About 80 percent of the prompt tokens are processed again each turn, because the closing line "Write Tom's next message." comes after the last point the model can restart from. Layouts that avoid it, with one message per line or as a real chat, saved 7 and 14 percent of the time. The share of conversations that met the goal moved as well, so every template would need testing again. Not worth it for now.
- **Conversations do not waste turns.** Most are settled within three messages of the end, so ending them earlier would save little.

## Hosted models (2026-12-25, OpenRouter)

Judging was scored on 95 labelled conversations (22 salary, 50 plain goals, 23 layoffs). Then each model played the same 61 conversations in four scenarios, all scored by the same judge. "Goal met" is for the two drafted scenarios. The rating is out of 5, given blind by GPT-5.6 Luna on 7 to 11 conversations per model, so small differences mean nothing.

| Model | Judge right | Goal met | Rating |
|---|---|---|---|
| DeepSeek V4.1 Flash 1214 | 89 of 95 | 29 of 30 | 4.3 |
| DeepSeek V4.1 Flash 1017 | 90 of 95 | 30 of 30 | 4.1 |
| Qwen 3.8 Flash | 89 of 95 | 29 of 30 | 3.8 |
| Claude Haiku 5.5 | 85 of 95 | 14 of 30 | 3.7 |
| Gemma 4 31B | 87 of 95 | 27 of 30 | 3.3 |
| Nemotron 3.5 Super VL (free) | 85 of 95 | not played | |
| Local `gemma4:e4b-it-qat` | not scored on the same set | 20 of 30 | not rated |

- **A stronger model does not make a draft harder.** DeepSeek does what the brief says, and the brief says to agree once two things have been dealt with. Haiku refused more often only because it repeated itself: 16 of 61 conversations came to a natural end, against 57 to 61 for the others.
- **Conditions in a brief are skipped, plain instructions are followed.** "If you are set in your ways, first offer less" changed nothing in 150 conversations. The same as a plain instruction to those people took the most stubborn from 21 of 30 to 13 of 30. It was replaced by deciding before speaking, see the next section.
- **Set a longest answer.** OpenRouter sets credit aside for the longest answer possible on every open request. Without `max_output_tokens`, a balance of 10 dollars was refused with a few dozen requests open.
- **Reasoning can cost more than everything else.** Mistral Large 4 used 3,000 hidden tokens for one verdict, 16 to 80 times the price of the cheap models. Intellect-4, GLM 5.3 and Gemini 3.8 Flash cannot turn it off either.
- **List prices are a lower bound.** DeepSeek 1214 was billed at 2 to 3 times its list price, about 0.09 dollars per 100 conversations.
- **Free models are for judging at most.** They allow 20 requests a minute and 1,000 a day after buying 10 credits. A conversation takes about 15. Particle-1 was refused on 29 of 95 requests all the same.

## People who decide for themselves (2026-12-25)

**What was wrong.** Drafted people said yes because their brief told them to. Code put the same fact and the same offer in both briefs, and people agreed once they had heard both. Your side had the answer before it knew the question. The agents themselves never shared a private brief.

**What matters.** Some conversations should be easy, so do not aim for a success rate. Check instead that a good approach beats a poor one, that stubborn people are harder to convince than easygoing ones, and that the conversation shows a believable reason for the yes or the no. We have no real conversations to compare with, so the percentages stay "in simulation".

**How it was tested.** Each scenario was played with two fixed approaches, "listen" (ask what holds them back, then answer that) and "push" (demand, never ask, call concerns excuses), against openness 1 to 2 and 4 to 5. Wording was tuned on ten known drafts. Ten fresh ones, with news, groups, German and Spanish, were used for checking. They are no longer fresh: write new descriptions for the next change. DeepSeek V4.1 Flash 1214 was the judge throughout.

Goal met on the fresh scenarios:

| Version | Easygoing, listen | Easygoing, push | Stubborn, listen | Stubborn, push |
|---|---|---|---|---|
| Before, DeepSeek | 19 of 20 | 17 of 20 | 18 of 20 | 18 of 20 |
| Now, DeepSeek | 22 of 30 | 18 of 30 | 20 of 30 | 11 of 30 |
| Now, local `gemma4:e4b-it-qat` | 4 of 10 | 1 of 10 | 2 of 10 | 1 of 10 |

What we learned:

- **Wording alone does not stop people giving in.** Eight versions of the brief still had stubborn people agree to a pushy approach in most conversations. Models write a polite line first and the decision follows from it. One refused four times, then agreed "not to keep going round in circles".
- **Let them decide before they speak.** With `decides_first`, someone fills in a small form in the same call, and only its message is said (`conversation/stance.py`). This is what made approaches and characters differ.
- **Ask small models yes or no questions.** On a scale from "not at all" to "completely", the local model noted "completely" 20 times and still refused. With "is the reason answered?" and "is the worry eased?", note and answer nearly always agree.
- **The local model is still too stubborn.** It met the goal in 8 of 40 fresh conversations, with 2 compromises, and only 7 of 40 came to a natural end. The rest repeat a no until the messages run out. Softening "the answer is no, and it stays no" to "starts out against it, and can be won over" made no real difference (8 of 40 before it as well).
- **Do not hand your side an offer.** As a plain suggestion, without saying whom it would convince, it still removed the difference between approaches.
- **People now ask for things the description does not have**, such as proof that a cancellation was sent or evidence that a market can grow. That is useful to the user: it shows what to bring. A thin description now gives low odds.
- **In a group, whoever is asked last answers.** The first name in a message used to decide, so in "Mum, I hear you. Dad, will you agree?" Mum answered, six times running, and Dad never spoke. Groups simulated before this fix are not comparable.
- **Always test a change on the local model too.** The first version that worked on DeepSeek gave 6 of 40 there.
- **Check that a test uses the new drafts.** One local run reused files with the old wording and had to be repeated.
- **A prompt change is only tested on the model it ran on, and one run per cell shows only large differences.**

Still open:

- **First: make the local model less stubborn, before this is merged to `main`.** It is the free default. Without `decides_first` but with the new briefs, it met the goal in 14 of 20 conversations on five known scenarios and 15 of 20 ended naturally, but pushing worked in 6 of 10. Options: use the step only on hosted models, or find out why its own side offers so little that is concrete. Ending a conversation in code after a few refusals with nothing new would also save time.
- The templates do not use `decides_first`. Their odds were tuned without it, so each needs testing before it is switched on.
- Pushing did no worse than listening for the two scenarios that give news. "Push for a yes" may simply be a poor test of news.
- Scenarios drafted before 2026-12-25 keep their old briefs and stay too easy. Draft them again.
- DeepSeek is billed at about three times the estimate our test scripts made from its list price. Trust the usage figure of the OpenRouter key.

## Reading the results

- Eight tries per approach is too few to separate approaches. In the 32-run salary simulation the best two were 4 of 8 and 3 of 8, with intervals of 22 to 78 and 14 to 69 percent.
- Overlapping intervals are a poor test. Two approaches that truly work 40 and 70 percent of the time were told apart in 28 percent of simulations with 25 runs each. Testing the difference at 5 percent finds 61 percent, but someone who adds runs and looks six times then gets a false claim in about 20 percent of cases. We test at 1.5 percent: it finds 38 percent at 25 runs, 73 at 50 and 97 at 100, and six looks give a false claim in about 7 percent. These figures are calculated for coin flips, not measured on a model.
- The local model is agreeable. Templates need a stated limit and a stated way to change someone's mind, or the results bunch at 0 or 100 percent. The investor pitch was rewritten for this reason.
- People need to be told what is enough and when to give ground. Drafted people asked for more each time they got an answer, until the messages ran out. The investor pitch says "once you have heard both, offer the meeting", and drafts said the same kind of thing until 2026-12-25. That made them far too easy, see "People who decide for themselves".
- What someone wants to hear and what the user can say must be the same thing. The model wrote them as two answers that nearly matched: a guaranteed scholarship was wanted, a guaranteed internship was offered, and nobody gave way. Code then put the user's words in both briefs, which fixed that but let every approach succeed. Since 2026-12-25 neither side gets them.
- Whoever has to be satisfied must recognise the answer. In the layoff template Jordan went on asking "why me?" in 25 of 30 conversations after hearing the full reason, because nothing said that this was the answer. Rachel had none to give at all before that, only "cost".
- The layoff template met its goal in 32 of 33 conversations. It now asks for a real reason and for Jordan to move on to what comes next: 21 of 30 by the judge, 16 by a reader, with 3 unclear. The judge is too kind to "Lead with empathy" (10 of 10, against 7), because it counts offers that Jordan never answered. Jordan still asks why more than once in 26 of 30.
- Test on descriptions that did not shape the fix. Eight tuned drafts looked right while three of four new ones had the user argue the other side's case.
- Random draws need spreading when runs are few. With five runs per approach, the first one met the best mood four times and the next once, so part of the difference was luck. Moods and traits are now dealt out evenly within each approach.
- Look at how conversations ended before explaining why they failed. All 75 of these stopped at the limit of 12 messages, and none of the misses was a refusal. The report now says so under "Where it went wrong". With a limit of 20, 58 of 75 met the goal instead of 37 (fixed judge, 25 per approach), and 27 came to an end by themselves. The template now allows 20. The same went for the investor pitch (14 of 30 with 14 messages, 20 of 30 with 22) and the salary talk (9 of 39 with 16, 18 of 40 with 24), so both were raised.
- Saved simulations keep the scores they were given. Judge fixes do not change them, so older simulations can disagree with newer ones.

## Web app

- Charts of who did the talking and of when a conversation was decided were tried and removed. Neither told the approaches apart.
- Three designs exist. Only the third is developed. The others are frozen builds of the tags `design-1-poster.1` and `design-2-dashboard`, started with `convosim-web --design 1` or `2`. They use the live API, so removing or renaming an API field breaks them.
- Using `Scenario` as a request body makes FastAPI publish two TypeScript types for it, one for input and one for output, and they do not fit each other. The save route takes a plain object and validates it itself, which also lets it say what is wrong in one sentence.
- Mona Sans draws tabular digits in a monospaced style, so `tabular-nums` is not used.

## Reliability

- **Stop the model server in the middle of a run after changing providers or the engine.** Before, 100 runs went on for about 11 minutes after it died. Now a run stops after about 34 seconds and keeps what finished.
- **A conversation without a result is not a failure of the approach.** Only scored conversations are counted. Before, a dead server read as "It didn't work in any of 100".
- **Hosted models disappear.** Groq withdrew our default model in August 2026. Check the provider's list when a hosted run cannot find its model.
