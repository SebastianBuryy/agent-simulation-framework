import { Check, X } from 'lucide-react'
import { useInView } from 'motion/react'
import { type ReactNode, useRef } from 'react'
import { night } from './night'

type EngineCheck = { title: string; text: string; wrong: ReactNode; right: ReactNode }

/** What the engine checks itself, each with a mistake from our tests (docs/lessons.md). */
const CHECKS: EngineCheck[] = [
  {
    title: 'A yes has to be quoted',
    text: 'The judge has to point to the words, and code checks that somebody said them. It agreed with our own labels on 89 of 95 conversations.',
    wrong: (
      <>
        <q>I might have a look</q>
        <s>Counted as a yes</s>
      </>
    ),
    right: (
      <>
        <q>I might have a look</q>
        <strong>Not a yes</strong>
      </>
    ),
  },
  {
    title: 'Advice gets a second opinion',
    text: 'Asked to rate its own picks, a model recommended lines that had made people angrier. Now every line is checked in a question of its own.',
    wrong: (
      <>
        <span>Pick a line and rate it</span>
        <s>3 bad lines recommended</s>
      </>
    ),
    right: (
      <>
        <span>Pick a line. Then ask: did it help?</span>
        <strong>All 3 turned down</strong>
      </>
    ),
  },
  {
    title: 'Your plan is copied, not written',
    text: 'The 8% was the other side’s offer, not yours. So the lines in your plan are copied from your conversations, and code compares every word.',
    wrong: <s>Accept the 8% increase</s>,
    right: (
      <>
        <q>{night.plan.money}</q>
        <strong>Said word for word</strong>
      </>
    ),
  },
]

/** The mistake is crossed out when it comes into view, and then the answer appears. */
function Exhibit({ title, text, wrong, right }: EngineCheck) {
  const card = useRef<HTMLLIElement>(null)
  const isSeen = useInView(card, { once: true, amount: 0.5 })
  return (
    <li ref={card} data-seen={isSeen}>
      <div className="exhibit">
        <div data-side="wrong">
          <p>
            <X aria-hidden="true" /> In our tests
          </p>
          {wrong}
        </div>
        <div data-side="right">
          <p>
            <Check aria-hidden="true" /> With the engine
          </p>
          {right}
        </div>
      </div>
      <h4>{title}</h4>
      <p className="soft">{text}</p>
    </li>
  )
}

export function Checks() {
  return (
    <>
      <h3 className="checks-title">What we don’t leave to the model</h3>
      <ul className="checks">
        {CHECKS.map((check) => (
          <Exhibit key={check.title} {...check} />
        ))}
      </ul>
    </>
  )
}
