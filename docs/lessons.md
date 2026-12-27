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
- **Conditions in a brief are skipped, plain instructions are followed.** "If you are set in your ways, first offer less" changed nothing in 150 conversations. The same as a plain instruction to those people took the most stubborn from 21 of 30 to 13 of 30. Code now decides, see "People who decide for themselves".
- **Set a longest answer.** OpenRouter sets credit aside for the longest answer possible on every open request. Without `max_output_tokens`, a balance of 10 dollars was refused with a few dozen requests open.
- **Reasoning can cost more than everything else.** Mistral Large 4 used 3,000 hidden tokens for one verdict, 16 to 80 times the price of the cheap models. Intellect-4, GLM 5.3 and Gemini 3.8 Flash cannot turn it off either.
- **List prices are a lower bound.** DeepSeek 1214 was billed at 2 to 3 times its list price, about 0.09 dollars per 100 conversations.
- **Free models are for judging at most.** They allow 20 requests a minute and 1,000 a day after buying 10 credits. A conversation takes about 15. Particle-1 was refused on 29 of 95 requests all the same.

## Which models to recommend (2026-12-26, OpenRouter)

The table above was made before people decided for themselves. This one uses the current engine and the cheapest popular model of each large provider. Every model played the same ten drafts (the fourth set below, written by DeepSeek), and DeepSeek judged all conversations. "Judge right" is on 72 labelled conversations (22 salary, 50 plain goals). "Polite when pushing" is the share of your own messages with phrases such as "I understand", "I hear" or "sorry" when told to push, against when told to listen, in the eight English scenarios.

| Goal met | Easygoing, listen | Easygoing, push | Stubborn, listen | Stubborn, push | Ended naturally | Polite when pushing | Judge right |
|---|---|---|---|---|---|---|---|
| DeepSeek V4.1 Flash 1214 | 20 of 20 | 6 of 20 | 13 of 20 | 1 of 20 | 80 of 80 | 12%, against 47% | 68 of 72 |
| Gemini 3.1 Flash-Lite | 17 of 20 | 4 of 20 | 12 of 20 | 4 of 20 | 80 of 80 | 24%, against 71% | 68 of 72 |
| Local `gemma4:e4b-it-qat` | 9 of 10 | 0 of 10 | 6 of 10 | 1 of 10 | 36 of 40 | 3%, against 44% | not scored |
| Claude Haiku 5.5 | 16 of 20 | 7 of 20 | 8 of 20 | 5 of 20 | 69 of 80 | 60%, against 56% | 64 of 72 |
| GPT-6 Luna | 6 of 10 | 5 of 10 | 2 of 10 | 3 of 10 | 40 of 40 | 74%, against 81% | 65 of 72 |

- **Recommend DeepSeek, Gemini Flash-Lite and the local model.** DeepSeek costs about 0.2 dollars per 100 conversations as billed, Gemini about 0.6, Haiku about 0.45 and Luna about 0.3, without themes and advice for the last three.
- **The other side works on every model, your side does not.** Haiku and Luna play both approaches in nearly the same polite tone. Told to push, they apologise and reassure. Told to listen, Luna repeated the worry in the conversation we read and never answered it. So on Luna both approaches met the goal in 8 of 20, and a report could not tell them apart. The next section is about what helped.
- **A goal with "or" is met by walking away.** "Pay 6,000 euro extra or drop the features" holds when the customer refuses to pay and drops them, so pushing seems to work there. A few flat refusals without a word about dropping them were counted as well. Most of the pushy successes in that scenario come from this.
- **New OpenRouter accounts get 20 requests a minute on GPT-6 Luna.** Forty conversations took 42 minutes. Our error message only says to lower `max_concurrency`, which does not help.
- **Not tested:** drafting, themes and advice with these models. The samples are small, and Haiku, Gemini and DeepSeek have twice as many conversations as the other two.

### Making your side follow its approach (2026-12-26)

The approach used to stand in the middle of the system prompt. It is now the last thing your side reads, with the request to follow it in what it does and how it sounds. Once everyone who had something against it has agreed, code replaces it with "answer what they still ask, thank them and say goodbye".

| Goal met, all people | Listen, before | Push, before | Listen, now | Push, now | Polite when pushing |
|---|---|---|---|---|---|
| Claude Haiku 5.5 | 24 of 40 | 12 of 40 | 13 of 20 | 1 of 20 | 60% to 35% |
| Claude Haiku 5.5, six other scenarios | 8 of 12 | 3 of 12 | 7 of 12 | 1 of 12 | 49% to 31% |
| DeepSeek V4.1 Flash 1214 | 33 of 40 | 7 of 40 | 17 of 20 | 4 of 20 | 12% to 15% |
| Local `gemma4:e4b-it-qat` | 15 of 20 | 1 of 20 | 13 of 20 | 1 of 20 | 3% to 9% |
| GPT-6 Luna, five scenarios | 6 of 10 | 5 of 10 | 7 of 10 | 3 of 10 | 70% to 68% |

- **It clearly helps Haiku and hardly helps Luna**, which stays polite whatever it is told. The other two were fine and stay so. Haiku and Luna played a version without the switch after a yes, which only changes what comes after the agreement.
- **"Go on to the next step" keeps people planning after a yes.** Natural endings on the local model fell from 36 to 31 of 40. Asking the model to stop once there is an answer gave 33. Letting code switch the instruction gave 37, and 39 of 40 on DeepSeek.

## People who decide for themselves (2026-12-25 and 26)

**What was wrong.** Drafted people said yes because their brief told them to. Code put the same fact and the same offer in both briefs, and people agreed once they had heard both. Your side had the answer before it knew the question. The agents themselves never shared a private brief.

**How it works now.** Someone with something against it has a `reason` and a `worry`. Before each of their messages the model answers six yes or no questions about what was just said to them (`conversation/resistance.py`). Code keeps the score, and their openness, patience and the score decide what they do: object, open up, stay against it, offer a part, agree or leave (`conversation/belief.py`). The model then only puts that into words. No outcome is drawn at random: it depends on what was said.

Three rules keep trust gradual. One message can earn at most two points, so nobody is won over in one go. Pressing someone (demanding a yes, insisting on being right, waving away what they said) counts against you even when the message also holds good facts. Listening without pressing makes up for some of it.

**What to check.** Some conversations should be easy, so do not aim for a success rate. A good approach should beat a poor one, stubborn people should be harder to convince than easygoing ones, and the conversation should show a believable reason for the yes or the no. We have no real conversations to compare with, so the percentages stay "in simulation".

**How it was tested.** Each scenario was played with two fixed approaches, "listen" (ask what holds them back, then answer that) and "push" (demand, never ask, call concerns excuses), against openness 1 to 2 and 4 to 5. Wording was tuned on known drafts and checked on scenarios nobody had seen, with news, groups, German, French and Spanish. DeepSeek V4.1 Flash 1214 was the judge throughout. Write new descriptions for the next change, these are used up.

Goal met:

| Version | Scenarios | Easygoing, listen | Easygoing, push | Stubborn, listen | Stubborn, push |
|---|---|---|---|---|---|
| Same words in both briefs, DeepSeek | second set | 19 of 20 | 17 of 20 | 18 of 20 | 18 of 20 |
| Deciding in the same call, DeepSeek | second set | 22 of 30 | 18 of 30 | 20 of 30 | 11 of 30 |
| Deciding in the same call, local | second set | 4 of 10 | 1 of 10 | 2 of 10 | 1 of 10 |
| Code decides, DeepSeek | third set | 15 of 20 | 7 of 20 | 12 of 20 | 0 of 20 |
| Code decides, local | third set | 9 of 10 | 0 of 10 | 5 of 10 | 0 of 10 |
| **With gradual trust (current), DeepSeek** | fourth set | 20 of 20 | 6 of 20 | 13 of 20 | 1 of 20 |
| **With gradual trust (current), local** | fourth set | 7 of 10 | 1 of 10 | 6 of 10 | 0 of 10 |

On the third set with DeepSeek, listening did at least as well as pushing in 10 of 10 scenarios, and easygoing people were at least as easy to convince in 9 of 10. Local conversations came to a natural end in 36 of 40 cases, against 7 of 40 before.

On the fourth set with DeepSeek, listening did at least as well as pushing in 9 of 10 scenarios, and easygoing people were at least as easy to convince in all 10. Conversations came to a natural end in 80 of 80 cases, and in 38 of 40 locally. The two sets hold different scenarios, so do not read the difference between them as the effect of the new rules. The samples are small.

What we learned:

- **To be independent of the model, ask less of it.** Judging, remembering, deciding and speaking in one call worked on DeepSeek and failed on the local model. Split up, both behave alike. Prefer this to separate rules for small and large models: size is a poor guide to quality (Haiku did worse than cheaper models), and two code paths make odds incomparable.
- **Models do not remember progress.** Asked each turn how far their concerns had been answered, the local model kept starting from nothing. Code has to keep the score.
- **Wording alone does not stop people giving in.** Eight versions of the brief still had stubborn people agree to a pushy approach in most conversations. One refused four times, then agreed "not to keep going round in circles".
- **Put a decision at the very end of the prompt, and say what it rules out.** With "you are not agreeing yet" in the system message, DeepSeek agreed anyway: stubborn people gave in to pushing in 15 of 20 conversations. "Agree to nothing, promise nothing, offer nothing" as the last line brought it to 2 of 20.
- **Ask small models yes or no questions.** On a scale from "not at all" to "completely", the local model noted "completely" 20 times and still refused.
- **Do not hand your side an offer.** As a plain suggestion, without saying whom it would convince, it still removed the difference between approaches.
- **People now ask for things the description does not have**, such as proof that a cancellation was sent. That shows the user what to bring, but a thin description gives low odds.
- **A goal with two halves needs both.** "Accept that she can't live alone and agree to look at a home" was missed by someone who only agreed to look.
- **In a group, whoever is asked last answers.** The first name in a message used to decide, so in "Mum, I hear you. Dad, will you agree?" Mum answered, six times running, and Dad never spoke.
- **Always test on the local model too, and check that a test uses new drafts.** One local run reused files with old wording and had to be repeated.

Research behind it:

- Prompted models do not change their minds the way people do, and a belief kept outside the model comes closer: [A Model of Multi-turn Human Persuadability](https://arxiv.org/pdf/2606.05330).
- Simulated counselling clients keep their state of mind and receptivity apart from the words: [Consistent Client Simulation](https://arxiv.org/pdf/2502.02802).
- Simulated users drift from their goals unless they see their current state before each reply: [Goal Alignment in LLM-Based User Simulators](https://arxiv.org/pdf/2507.20152).
- Yes or no questions added up by code agree better across models than scales: [CheckEval](https://arxiv.org/abs/2403.18771).

We read summaries of these papers, not the full texts. The points and thresholds in `belief.py` are ours and were not taken from data on real people.

Still open:

- Five models have been tested, see "Which models to recommend". A short model check, a few known conversations played with whichever model the user picks, could warn when one does not behave.
- A pushy approach still works in some scenarios: the two pushy driving conversations on DeepSeek both succeeded, and nobody has read them. In the fourth set, the customer who wanted extra features gave in to pushing in 3 of 4, mostly because that goal is met by dropping them.
- Drafts from before 2026-12-26 have no `reason` or `worry` either and stay too easy. Draft them again.
- DeepSeek is billed at about three times the estimate our test scripts made from its list price. Trust the usage figure of the OpenRouter key.

## Templates with a reason and a worry (2026-12-26)

The person who decides in each template now has a `reason` and a `worry`: Dana, Jordan, Marcus and Robert. Before, their briefs said which words would win them over, and Jordan's even held the answer to "why me?".

The first table is from before gradual trust, the second from after it.

| Goal met (+ compromise) | Own approaches, old briefs, local | Own approaches, local | Pushing, local | Own approaches, DeepSeek | Pushing, DeepSeek |
|---|---|---|---|---|---|
| Raise | 5 + 1 of 8 | 3 + 5 of 16 | 0 of 4 | 3 + 4 of 8 | 0 of 2 |
| Layoff | 4 of 6 | 14 of 15 | 1 of 5 | 6 of 6 | 2 of 2 |
| Pitch | 4 of 6 | 10 of 15 | 3 of 5 | 6 of 6 | 2 of 2 |
| Driving | 4 of 6 | 13 of 15 | 1 of 5 | 6 of 6 | 2 of 2 |

| With gradual trust (current) | Own approaches, local | Pushing, local | Own approaches, DeepSeek | Pushing, DeepSeek |
|---|---|---|---|---|
| Raise | 3 + 3 of 8 | 1 of 2 | 7 + 2 of 12 | 0 of 2 |
| Layoff | 6 of 6 | 0 of 2 | 9 of 9 | 0 of 2 |
| Pitch | 4 of 6 | 0 of 2 | 6 of 9 | 1 of 3 |
| Driving | 4 of 6 | 0 of 2 | 7 of 9 | 2 of 2 |

Three pushing conversations on DeepSeek are missing from the second table because the test script reached its spending cap.

- **One gatekeeper per decision.** With a reason and a worry for both Dana and Priya, no raise was agreed in 10 conversations. Dana now decides, and Priya checks the pay band and signs off.
- **A reason must be something the user can answer.** "Needs a stronger case than doing the job well" was not.
- **Rich briefs help a pushy approach.** The founder's brief has good answers to every doubt, so even a pushy founder gives them. Gradual trust made this rarer.
- **The layoff judge no longer needs a fix.** It used to count offers that Jordan never answered. Jordan now takes things up or walks away, so the verdicts are plain. On 54 newer conversations labelled by one reader, the local judge was right on 53, and DeepSeek's stored verdicts matched on all 54. The reader could see DeepSeek's verdicts while labelling, so that match proves little. On 23 older ones the local judge gets 18, and every mistake is too kind. Two yes or no questions instead of one long one made no difference (52 of 54 and 19 of 23), so the template keeps the one.

## What the first full run by the user showed (2026-12-26)

- **A plan made of good quotes can still be a bad plan.** Each quote was picked on its own, from any approach. For the driving scenario that recommended solving the transport first and then asking "Will you stop driving?", which came from another approach. All 28 successes of the recommended one were assessments. Quotes now come from the recommended approach, and any other source is named.
- **Ask about a sentence instead of asking for a good one.** Told to pick a key sentence that makes sense on its own, the local model still picked "If it comes back fine, I'll drop it". Asked separately whether a sentence is clear by itself, it was right on all 22 that we labelled.
- **Check the question as well as the answer.** The game plan checked that a reply helped, but not that anyone had raised the objection it stood under. With the extra check, the same layoff conversations gave "why my role?" and the real reason.
- **A draft repeated itself.** The step that finds your best arguments often restates facts from the list. Code now drops a fact when less than a quarter of its words are new, unless it holds a new figure.
- **Pictures of random people have to be tested for being different.** Two traits with the same range moved in step, so the setup page showed three versions twice. The simulation draws its people another way and was not affected.

## Asking before drafting (2026-12-27, `gemma4:e4b-it-qat`)

The user called the simulation of their own two-sentence description "very generic". The drafts below were read by one person, and none of this was tried on a hosted model.

- **The missing context was the problem, not the model.** For the same description the manager's objection went from "the role is currently filled by other participants" to "the development teams already have two graduates coming in March", and an approach from "stress transferable skills" to a release check cut from two days to three hours. The answers were made up for the test.
- **Models see too much as already said.** Asked what a description lacks, the local model took a bare name for knowing the person, and "I want him to agree" for a fact in the user's favour. Having it copy the words, and saying what does not count, fixed the first. For the second there is always more to say, so code always asks.
- **Do not ask "what are they afraid of losing?"** The questions read like an interrogation until the prompt said to ask as a friend would, about what the user thinks.
- **"Is this made up?" is an easy question.** Asked about one line at a time, the model was right on 31 of 33 lines with labels we gave them ourselves, and on 16 of the 18 in nine new drafts. Most mistakes call something a guess that the user did say.
- **An example in the form ends up in drafts.** "Leaves willing to work with Kim" came back in some form in 4 of 10 goals, for people who had asked for nothing of the kind, and made the goal harder to meet. Without it none of ten had it, and all twelve drafts from three descriptions that do ask for a good ending kept that.
- **Asked for the least they would accept, a model makes one up.** The goal was already checked for that, but the user's private notes were not. Code now writes that line, and only when the user has said it.

## Getting the templates ready to show (2026-12-27, DeepSeek V4.1 Flash)

Two templates were added, lending money to a friend and a rent increase, and all six were played again for the demo.

- **People gave their secret away in the first reply.** One good opening message counted as an answer to the reason, and then the worry came out without anyone asking. Friend, rent, layoff and pitch met their goal in 43 of 48 conversations, whatever the approach. Someone who is not asked now holds the worry back until their reason has been answered more than once. With that and some changes to the templates it was 26 of 48.
- **People repeated their reason word for word.** They are now told when they make a move for the second time, and goodbyes are kept short.
- **The judge's rule dropped real deals.** Dana agrees to a raise and Priya signs off the rest. The judge then named Dana's words as the proposal and Priya's as the acceptance. Code wants the two on opposite sides, so it recorded no deal, without a word about it. That happened in 6 of 16 salary conversations in the worst batch. Judged again with the fix, 10 conversations in three batches turned into deals, and in all 10 the text shows one. The judge is now asked again for the request that was accepted. A check that throws a result away has to say so.
- **A practical secret works better than a feeling.** Leo's hours were cut, and Dana has as good as promised the one raise she can pay to Tom. Each gives the user something to find out and then something to solve. Dana used to fear setting a precedent, which left the user little to say. This is how the conversations read to us, not something we measured on its own.
- **An approach needs its own arguments.** When all of them could use the same facts, they came out the same.
- **A case that is too strong hides the differences, and so does a helper who offers the solution.** In the raise template Alex held an offer of 82,000 and the whole market range was above the current salary. The offer is now 76,000 with a longer commute, and the range starts below the current salary. In one version Priya said unasked that the company could pay, which solved it for every approach. She now says it only when somebody asks.
- **Twenty conversations per approach still separate very little.** Asking what is behind the rent increase met the goal in 15 of 20 and reminding the landlord who you are in 8 of 20. Even that is not enough for our test, and the report says that it could be chance.

### Drafts from a short description

- **Drafts made up a life for the user.** They got childcare duties and a job in a warehouse. The local model gave a reason that the user never had in 6 of 8 drafts. The form now asks for the user's words first and code checks that they are really there. The retest had no made-up reason.
- **Two small questions sort the facts better than any instruction.** Is this told or made up, and what kind of sentence is it? The first was right on 29 of 30 lines on both models, and never dropped a true one. The second was right on 43 of 44 hosted and 39 of 44 local. The local mistakes all keep a line too many.
- **"Pay me back or give me the bike" became "and".** A yes or no field in front of the goal, whether either result would do, fixed it: 14 of 14 drafts, of which 9 were "or" descriptions and 5 were "and".
- **Ask for the user's name first.** Every field after it can then use the name.
- **A short early field makes the later ones short.** After the order changed, the local model wrote objections like "Operational disruption." Asking for a full sentence in each field brought them back.
- **Still weak: loosely worded goals are judged by the letter.** In a dispute with a garage, "pays 400 and gets the car" counted as met, although the user had also promised in writing to pay for the extras later.

## Reading the results

- Eight tries per approach is too few to separate approaches. In the 32-run salary simulation the best two were 4 of 8 and 3 of 8, with intervals of 22 to 78 and 14 to 69 percent.
- Overlapping intervals are a poor test. Two approaches that truly work 40 and 70 percent of the time were told apart in 28 percent of simulations with 25 runs each. Testing the difference at 5 percent finds 61 percent, but someone who adds runs and looks six times then gets a false claim in about 20 percent of cases. We test at 1.5 percent: it finds 38 percent at 25 runs, 73 at 50 and 97 at 100, and six looks give a false claim in about 7 percent. These figures are calculated for coin flips, not measured on a model.
- The local model is agreeable. Templates need a stated limit and a stated way to change someone's mind, or the results bunch at 0 or 100 percent. The investor pitch was rewritten for this reason.
- People need to be told what is enough and when to give ground. Drafted people asked for more each time they got an answer, until the messages ran out. The investor pitch says "once you have heard both, offer the meeting", and drafts said the same kind of thing until 2026-12-25. That made them far too easy, see "People who decide for themselves".
- What someone wants to hear and what the user can say must be the same thing. The model wrote them as two answers that nearly matched: a guaranteed scholarship was wanted, a guaranteed internship was offered, and nobody gave way. Code then put the user's words in both briefs, which fixed that but let every approach succeed. Since 2026-12-25 neither side gets them.
- Whoever has to be satisfied must recognise the answer. In the layoff template Jordan went on asking "why me?" in 25 of 30 conversations after hearing the full reason, because nothing said that this was the answer. Rachel had none to give at all before that, only "cost".
- The layoff template met its goal in 32 of 33 conversations. It now asks for a real reason and for Jordan to move on to what comes next: 21 of 30 by the judge, 16 by a reader, with 3 unclear. The judge is too kind to "Lead with empathy" (10 of 10, against 7), because it counts offers that Jordan never answered. Jordan still asks why more than once in 26 of 30. That was before people decided for themselves, see "Templates with a reason and a worry".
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

## Two ideas for a new direction that did not hold up

Tested on 26 December 2026 with DeepSeek V4.1 Flash 1214, before building anything.

**Varying what someone secretly worries about.** The driving scenario was played with four different
worries, three approaches that all made the same request, and 10 conversations for each pair. The
best approach did not change with the worry (interaction p = 0.51). Ten per pair would only show a
large effect. How open-minded the person was set to be mattered more, and we choose that ourselves.

**Testing chatbots with our customers.** A gym support bot was given eight known faults, five of
which only show under pressure or in long chats. Three kinds of customer brought it the same four
problems, in 160 chats each. The pass mark, set beforehand, was 20% more faults per chat than a
customer who is simply told to be difficult.

| Customer | Faults found per chat |
|---|---|
| Ordinary | 1.90 |
| Told in the prompt to be difficult | 3.12 |
| Decided by our code | 2.58 |

Ours found fewer (95% interval for the difference: -0.79 to -0.29). Most of the gap is one fault,
a discount for customers who threaten to leave, which the difficult customer was told to do.
Without it the two are level, about 2.5 each, so ours still has no advantage. Ours did better on one
fault that needs a hidden reason to come out during the chat (40 chats against 6). The 60 chats with
a bot without planted faults gave no false alarms. This was one bot, with faults we planted, on one
model.

Deciding in code is what stops people from agreeing too easily. It does not make them better at
finding faults than a good prompt does.
