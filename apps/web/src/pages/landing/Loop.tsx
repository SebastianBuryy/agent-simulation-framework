import { type ReactNode, useRef } from 'react'
import { Anchor } from './Anchor'
import { useStep } from './useStep'

/** Who Leo was in the conversation that is played. */
const TRAITS = [
  { name: 'Openness', level: 4 },
  { name: 'Patience', level: 2 },
  { name: 'Warmth', level: 4 },
  { name: 'Directness', level: 2 },
]
const QUESTIONS = [
  { question: 'Does she ask what is wrong?', isYes: false },
  { question: 'Does she take in his reason?', isYes: true },
  { question: 'Does she have an answer to it?', isYes: true },
  { question: 'Does she take in his worry?', isYes: false },
  { question: 'Does she make it smaller?', isYes: false },
  { question: 'Is she pressing him?', isYes: false },
]
const SCORES = [
  { what: 'She takes in what holds him back', points: '+1' },
  { what: 'She has an answer to it', points: '+2' },
  { what: 'She presses him', points: '−1' },
]
const MOVES = [
  { move: 'Hold out', when: 'he isn’t convinced yet' },
  { move: 'Open up', when: 'she asks what is wrong, or has fully answered his reason' },
  { move: 'Offer a part', when: 'he is one point short and out of patience' },
  { move: 'Agree', when: 'she has earned the points' },
  { move: 'Leave', when: 'she keeps talking and brings nothing new' },
]

type Step = { label: string; title: string; text: string; more: ReactNode; lesson: string }

const STEPS: Step[] = [
  {
    label: 'Mia speaks',
    title: 'Leo doesn’t say yes to be nice',
    text: 'Language models like to agree. Ask one to play a stubborn friend and a few polite messages win him over. So Leo gets a mind of his own, and Mia only sees part of it.',
    more: (
      <div className="mind">
        <dl>
          <div>
            <dt>What he says</dt>
            <dd>Money has been tight since he moved.</dd>
          </div>
          <div data-hidden>
            <dt>What he keeps to himself</dt>
            <dd>His hours were cut, and he is afraid to promise a sum he can’t pay.</dd>
          </div>
          <div>
            <dt>Today’s mood</dt>
            <dd>Cheerful, and glad to see her.</dd>
          </div>
        </dl>
        <ul>
          {TRAITS.map(({ name, level }) => (
            <li key={name}>
              {name}
              <span role="img" aria-label={`${level} of 5`}>
                {[1, 2, 3, 4, 5].map((i) => (
                  <i key={i} data-on={i <= level} />
                ))}
              </span>
            </li>
          ))}
        </ul>
      </div>
    ),
    lesson:
      'Mood and character change with every conversation, and each way to ask meets the same 22 Leos. That keeps the comparison fair.',
  },
  {
    label: 'Read',
    title: 'The model only reads',
    text: 'Before Leo answers, the model gets six yes or no questions about what Mia just said. It doesn’t decide what they lead to.',
    more: (
      <ul className="questions">
        {QUESTIONS.map(({ question, isYes }) => (
          <li key={question} data-on={isYes}>
            <span>{question}</span> <b>{isYes ? 'yes' : 'no'}</b>
          </li>
        ))}
      </ul>
    ),
    lesson:
      'Why yes or no? Asked to rate how convinced it was, a small model answered “completely” 20 times and still refused.',
  },
  {
    label: 'Score',
    title: 'Code keeps the score',
    text: 'The answers become points, for his reason and for the worry behind it. One message earns two at most, so nobody is won over in a single go. This open Leo needs three. A stubborn one needs six.',
    more: (
      <>
        <ul className="questions">
          {SCORES.map(({ what, points }) => (
            <li key={what} data-on={points !== '−1'}>
              <span>{what}</span> <b>{points}</b>
            </li>
          ))}
        </ul>
        <div className="points" role="img" aria-label="2 of 3 points so far">
          <i data-on="true" />
          <i data-on="true" />
          <i />
        </div>
      </>
    ),
    lesson:
      'Models don’t remember progress. Asked every turn how far somebody had come round, one kept starting from nothing.',
  },
  {
    label: 'Move',
    title: 'Code picks his move',
    text: 'The score, his patience and what he has already done settle what happens next. There is no dice roll. It depends on what was said.',
    more: (
      <ul className="moves">
        {MOVES.map(({ move, when }, i) => (
          <li key={move} data-on={i === 0}>
            <b>{move}</b> <span>{when}</span>
          </li>
        ))}
      </ul>
    ),
    lesson:
      'Left to decide alone, one stubborn character refused four times and then agreed “not to keep going round in circles”.',
  },
  {
    label: 'Leo answers',
    title: 'The model finds the words',
    text: 'Only now does it write. The decision is the last thing it reads, together with everything that it rules out.',
    more: (
      <div className="words">
        <p>
          <b>The instruction</b>
          Your answer in this message is not yes: agree to nothing, promise nothing, offer nothing.
        </p>
        <p>
          <b>Leo</b>“[…] putting a number on the calendar right now feels like setting myself up to
          let you down.”
        </p>
      </div>
    ),
    lesson:
      'The place matters. Higher up in the prompt, stubborn people gave in to pressure in 15 of 20 tests. As the last line, in 2 of 20.',
  },
]

export function Loop() {
  const section = useRef<HTMLElement>(null)
  const step = useStep(section, STEPS.length)
  return (
    <section className="loop" ref={section} data-stage="3" data-minute="262">
      <Anchor id="how" />
      <div className="pin">
        <ol className="steps">
          {STEPS.map(({ label, title, text, more, lesson }, i) => (
            <li key={label} data-on={i === step}>
              <h2>{title}</h2>
              <p className="soft">{text}</p>
              {more}
              <p className="lesson">{lesson}</p>
            </li>
          ))}
        </ol>
        <div className="orbit" data-sky="ring" data-step={step} />
      </div>
      <div aria-hidden="true">
        {STEPS.map(({ label }, i) => (
          <div key={label} className="node" data-sky="label" data-on={i === step}>
            <span>{label}</span>
          </div>
        ))}
      </div>
    </section>
  )
}
