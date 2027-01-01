import { type ReactNode, useRef } from 'react'
import { Anchor } from './Anchor'
import { useStep } from './useStep'

const QUESTIONS = [
  { question: 'Does she ask what is wrong?', isYes: false },
  { question: 'Does she take in his reason?', isYes: true },
  { question: 'Does she have an answer to it?', isYes: true },
  { question: 'Does she take in his worry?', isYes: false },
  { question: 'Does she make it smaller?', isYes: false },
  { question: 'Is she pressing him?', isYes: false },
]
const MOVES = ['Hold out', 'Open up', 'Offer a part', 'Agree', 'Leave']

const STEPS: { label: string; title: string; text: string; more?: ReactNode }[] = [
  {
    label: 'Mia speaks',
    title: 'Leo doesn’t say yes to be nice',
    text: 'Language models like to agree. Ask one to play a stubborn friend and a few polite messages win him over. So here, the model never decides. Every message goes round this loop.',
  },
  {
    label: 'Read',
    title: 'The model only reads',
    text: 'It answers six yes or no questions about what Mia just said.',
    more: (
      <ul className="questions">
        {QUESTIONS.map(({ question, isYes }) => (
          <li key={question} data-on={isYes}>
            <span>{question}</span> <b>{isYes ? 'yes' : 'no'}</b>
          </li>
        ))}
      </ul>
    ),
  },
  {
    label: 'Score',
    title: 'Code keeps the score',
    text: 'Taking in his reason earns a point, answering it earns two, and pressing him costs one. No single message can win him over. This Leo needs three points. A more stubborn one needs six.',
    more: (
      <div className="points" role="img" aria-label="2 of 3 points">
        <i data-on="true" />
        <i data-on="true" />
        <i />
      </div>
    ),
  },
  {
    label: 'Move',
    title: 'Code picks his move',
    text: 'The score, his patience and what he has already said settle what he does next.',
    more: (
      <ul className="moves">
        {MOVES.map((move, i) => (
          <li key={move} data-on={i === 0}>
            {move}
          </li>
        ))}
      </ul>
    ),
  },
  {
    label: 'Leo answers',
    title: 'The model finds the words',
    text: '“[…] putting a number on the calendar right now feels like setting myself up to let you down.” The reason is his, the worry stays hidden until somebody asks, and it is Mia’s turn again.',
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
          {STEPS.map(({ label, title, text, more }, i) => (
            <li key={label} data-on={i === step}>
              <h2>{title}</h2>
              <p className="lede soft">{text}</p>
              {more}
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
