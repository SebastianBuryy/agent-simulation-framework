import type { ReactNode } from 'react'
import type { Run } from '../../api/generated/types.gen'
import { LEDGER } from './featured'

/** Why the people in a simulation can say no, shown on the conversation played above. */
export function Engine({ run }: { run: Run }) {
  return (
    <section
      id="how"
      className="grid scroll-mt-8 gap-x-16 gap-y-10 pt-28 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]"
    >
      <div>
        <h2 className="voice text-[clamp(2.5rem,4.6vw,4.75rem)]">They don’t say yes to be nice</h2>
        <div className="mt-6 max-w-[52ch] space-y-4 text-lg leading-relaxed text-muted">
          <p>
            Language models like to agree. Ask one to play a stubborn landlord, and a few polite
            messages are often enough. A rehearsal like that teaches you nothing.
          </p>
          <p>
            So here the model doesn’t decide. It reads each message and answers six yes or no
            questions about it. Code adds up the answers and settles whether the person holds out,
            opens up, offers a part, agrees or leaves. Only then does the model find the words.
          </p>
          <p>
            Everyone also has a reason they give you, a worry they keep to themselves, and a
            different temper in every conversation.
          </p>
        </div>
      </div>
      <Ledger run={run} />
    </section>
  )
}

function Ledger({ run }: { run: Run }) {
  const { needed, messages } = LEDGER
  return (
    <figure className="min-w-0">
      <ol className="space-y-3">
        {messages.map(({ turn, effect, points }) => {
          const said = run.turns.find((t) => t.index === turn)
          return (
            <li
              key={turn}
              className="grid gap-x-8 gap-y-4 rounded-2xl bg-surface p-5 shadow-card sm:grid-cols-[minmax(0,1fr)_13rem] sm:p-6"
            >
              <p className="leading-relaxed">{said?.text}</p>
              <div className="text-sm">
                <Score points={points} needed={needed} />
                <p className="mt-2.5 text-muted">{effect}</p>
              </div>
            </li>
          )
        })}
      </ol>
      <figcaption className="mt-5 max-w-[62ch] text-sm leading-relaxed text-muted">
        Mia’s messages from the conversation above. This Leo is open-minded, so three points win him
        over. A more stubborn one needs up to six, and pressure takes points away.
      </figcaption>
    </figure>
  )
}

function Score({ points, needed }: { points: number; needed: number }): ReactNode {
  return (
    <span className="flex items-center gap-3">
      <span className="flex gap-1" aria-hidden="true">
        {Array.from({ length: Math.max(points, needed) }, (_, index) => (
          <span
            key={index}
            className={`drawn h-5 w-5 rounded-md ${index < points ? 'bg-accent' : 'bg-line'}`}
          />
        ))}
      </span>
      <span className="font-semibold">
        {points >= needed ? `${points} points: a yes` : `${points} of ${needed} points`}
      </span>
    </span>
  )
}
