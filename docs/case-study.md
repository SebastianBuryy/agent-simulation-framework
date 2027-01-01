# convosim: making simulated people hard to convince

convosim lets you rehearse a difficult conversation, such as asking a friend for your money back or telling someone they are being laid off. You describe the people and a few ways to approach them. It plays each approach many times between simulated people, compares the results and gives you a plan with the words that worked.

[Try the demo](https://convosim.pages.dev) | [Read the code](https://github.com/SebastianBuryy/agent-simulation-framework)

![Three rows of 22 strings, one for each conversation between Mia and Leo. The first approach met the goal in 19 of 22, the others in 16 and 13.](images/conversations.jpg)

*Mia wants back the 600 pounds she lent Leo. Each string is one simulated conversation, and the warm ones ended with a plan for all of it.*

It began in 2025 as a university team project on Flask, MongoDB, AutoGen and GPT-4o. In December 2026 I rebuilt it from scratch, and this is what I learned on the way.

## The problem: everyone said yes

In an early version, the model got a description of a person and decided for itself when that person gave in. The conversations read well, but the results were useless.

I tested it with two fixed approaches. One listens: it asks what is holding the other person back, and answers that. The other pushes: it demands a yes and calls every concern an excuse. Stubborn people agreed to both equally often, in 18 of 20 conversations. If being rude works as well as listening, comparing approaches tells you nothing.

Better instructions did not solve it. I tried eight versions, and stubborn people still gave in to pushing most of the time. One refused four times and then agreed "not to keep going round in circles".

## The fix: the model reads, code decides

Anyone who is against the idea now has a reason they give openly and a worry they keep to themselves. Each time someone speaks to them, four things happen:

1. The model answers six yes or no questions about the message. Did it ask what is wrong? Did it answer the reason? Did it press?
2. Code turns the answers into points. One message can earn two at most, and pressure takes points away.
3. Code picks the next move from the points, and from how open and patient the person is: object, open up, offer a part, agree or leave.
4. The model puts that move into words.

These are the conversations that met their goal, out of 20 each:

| | Model decides | Code decides |
| --- | --- | --- |
| Easygoing, listened to | 19 | 20 |
| Easygoing, pushed | 17 | 6 |
| Stubborn, listened to | 18 | 13 |
| Stubborn, pushed | 18 | **1** |

Both columns were played by DeepSeek V4.1 Flash, each on its own set of scenarios. The gap between listening and pushing inside a column is the result that matters.

Splitting the work up also made the engine depend less on the model. When one call had to judge, remember, decide and speak, it worked on DeepSeek and failed on the small model that fits on my own graphics card. With small questions, both behave alike.

## Three more things I took away from the model

**Arithmetic.** A small local model reported £77,600 on a salary of £70,000 as a rise of 11.71 percent. It is 10.86. A larger model might get that right, but there is no reason to ask one. The model now copies the figure as it was said, and code does the sum, which is exact on every model and costs nothing.

**The last word on success.** A model judges whether each conversation met its goal, and early on it reported open offers as deals. Now it has to quote the words of agreement, and code looks for the quote in the conversation. The judge I use agreed with the labels on 89 of 95 test conversations.

That check had a bug of its own. In the worst batch it threw out 6 of 16 salary conversations as "no deal", because the judge had quoted two people on the same side. The result just looked like a harder scenario. A check that discards something now asks again first.

**Advice.** Asked to write advice, a model recommended "Accept the 8% increase", when 8 percent was the other side's offer. The game plan now copies lines from conversations that went well. Code compares them word for word, so a wrong copy is caught.

## Being careful with the numbers

A row of percentages looks convincing even when it is mostly luck, so the report only calls an approach clearly better when a statistical test supports it. Because people add runs and look again, the test is stricter than the usual 5 percent.

That has a cost. In the picture above, 19 against 16 looks like a win, but 22 conversations each are not enough to call it one, and the report does not. I would rather show an honest "too close to call" than a winner that changes on the next run.

The results describe simulated people. I have no real conversations to compare them with, and the rules for points are my own design, so I built convosim to help people prepare, not to predict what someone will say.

## An idea I dropped

If simulated people are hard to convince, they might also make good testers for customer service chatbots. I set a pass mark before building anything: find 20 percent more faults per chat than a customer who is simply told to be difficult.

Mine found fewer, 2.58 per chat against 3.12. The test covered one bot with faults I had planted, but it was enough to stop, and it cost far less than building the product first.

## How it is built

- **Engine:** typed, asynchronous Python with Pydantic. There is no agent framework, because the conversation loop is the part I most needed to control. Every model answer is checked against a schema, retries are limited and every simulation has a budget.
- **App:** FastAPI and SQLite, with live progress over server-sent events. The front end is React and TypeScript, with types generated from the API.
- **Models:** anything that speaks the OpenAI format. It runs free on a local model. On a hosted one, Mia's 66 conversations took about three minutes and $0.11 to play and judge.
- **Tests:** unit tests use a fake model, so they are fast and free. Changes to the judge are also run against labelled conversations, because one version passed every unit test and still got 9 of 22 wrong.

## What I would do next

- **Compare it with real conversations.** This is the biggest open question.
- **Check a model before trusting it.** One model I tried, GPT-6 Luna, stays polite even when told to push, so its approaches come out the same. A few known conversations could catch that before someone relies on a report.

The experiments behind all of this, including the ones that failed, are in [lessons learned](lessons.md).
