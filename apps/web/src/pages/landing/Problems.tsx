import { Check, X } from 'lucide-react'
import { useInView } from 'motion/react'
import { type ReactNode, useRef } from 'react'
import { night } from './night'

type Problem = { title: string; text: string; wrong: ReactNode; right: ReactNode }

/** Mistakes that real models made in tests, from docs/lessons.md. */
const PROBLEMS: Problem[] = [
  {
    title: 'They report deals nobody made',
    text: 'The judge has to quote the yes, and code checks that somebody said it. It agreed with our own labels on 89 of 95 conversations.',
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
    title: 'They can’t do percentages',
    text: 'Now the model only copies the figure that was said, and code does the sum.',
    wrong: (
      <>
        <span>£70,000 to £77,600</span>
        <s className="figure">11.71%</s>
      </>
    ),
    right: (
      <>
        <span>£70,000 to £77,600</span>
        <strong className="figure">10.86%</strong>
      </>
    ),
  },
  {
    title: 'They like their own advice',
    text: 'One picked lines that had made people angrier, and rated them well. Picking a line and checking it are now separate questions.',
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
    title: 'They put words in your mouth',
    text: 'The 8% was the other side’s offer, not yours. So your plan isn’t written by a model. It is copied from conversations, and code compares every word.',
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
function Exhibit({ title, text, wrong, right }: Problem) {
  const card = useRef<HTMLLIElement>(null)
  const isSeen = useInView(card, { once: true, amount: 0.5 })
  return (
    <li ref={card} data-seen={isSeen}>
      <div className="exhibit">
        <div data-side="wrong">
          <p>
            <X aria-hidden="true" /> A model alone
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

export function Problems() {
  return (
    <>
      <h3 className="problems-title">What else models get wrong, and what the engine does about it</h3>
      <ul className="problems">
        {PROBLEMS.map((problem) => (
          <Exhibit key={problem.title} {...problem} />
        ))}
      </ul>
    </>
  )
}
