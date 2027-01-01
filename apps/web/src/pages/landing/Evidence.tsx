import { Anchor } from './Anchor'

const PLAYED = 20
/** How often people agreed, from "People who decide for themselves" in docs/lessons.md. */
const TESTS = [
  {
    title: 'The first version',
    text: 'The model decided on its own. It hardly mattered what you said, and even stubborn people gave in to pushing.',
    rows: [19, 17, 18, 18],
  },
  {
    title: 'With the loop',
    text: 'Listening works, pushing backfires, and stubborn people are hard to win over.',
    rows: [20, 6, 13, 1],
  },
]
const PEOPLE = [
  'Easygoing, listened to',
  'Easygoing, pushed',
  'Stubborn, listened to',
  'Stubborn, pushed',
]

const PROBLEMS = [
  {
    problem: 'They report deals nobody made',
    answer:
      'The judge has to quote the yes, and code checks that somebody said it. It agreed with our own labels on 89 of 95 conversations.',
  },
  {
    problem: 'They can’t do percentages',
    answer:
      'A raise from £70,000 to £77,600 came back as 11.71 percent. Now the model copies the figure, and code works out the 10.86.',
  },
  {
    problem: 'They like their own advice',
    answer:
      'Asked to pick a line for you and to rate it, one chose lines that had made people angrier. Picking and checking are now separate questions.',
  },
  {
    problem: 'They make things up',
    answer:
      'Every line in your plan is copied from a conversation, and code compares it word for word.',
  },
]

export function Evidence() {
  return (
    <section className="evidence" data-stage="4" data-minute="290" data-free>
      <Anchor id="evidence" />
      <h2>What you say has to matter</h2>
      <p className="lede soft">
        That is the hard part of simulating people. We had them listened to and pushed, over and
        over, and counted how often they said yes.
      </p>
      <div className="tests">
        {TESTS.map(({ title, text, rows }, test) => (
          <figure key={title} data-now={test === 1}>
            <figcaption>
              <h3>{title}</h3>
              <p className="soft">{text}</p>
            </figcaption>
            <dl>
              {rows.map((yes, i) => (
                <div key={PEOPLE[i]}>
                  <dt>{PEOPLE[i]}</dt>
                  <dd>
                    <span className="lights" aria-hidden="true">
                      {Array.from({ length: PLAYED }, (_, k) => (
                        <i key={k} data-on={k < yes} />
                      ))}
                    </span>
                    <b>{yes}</b> of {PLAYED}
                  </dd>
                </div>
              ))}
            </dl>
          </figure>
        ))}
      </div>
      <p className="source soft">
        Played by DeepSeek V4.1 Flash, each time in scenarios that the rules weren’t tuned on.
      </p>

      <h3 className="problems-title">What else models get wrong, and what the engine does about it</h3>
      <ul className="problems">
        {PROBLEMS.map(({ problem, answer }) => (
          <li key={problem}>
            <h4>{problem}</h4>
            <p className="soft">{answer}</p>
          </li>
        ))}
      </ul>
    </section>
  )
}
