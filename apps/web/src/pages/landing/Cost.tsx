import type { CSSProperties } from 'react'
import { Anchor } from './Anchor'
import { night } from './night'

const minutes = (seconds: number) => `${Math.floor(seconds / 60)} min ${seconds % 60} s`
const count = (n: number) => n.toLocaleString('en')

const IN_A_ROW = Math.round(night.runs.reduce((total, run) => total + run.seconds, 0))
const MESSAGES = night.runs.reduce((total, run) => total + run.swings.length, 0)
const FIGURES = [
  { value: count(MESSAGES), name: 'messages spoken' },
  { value: count(night.calls), name: 'model calls to speak, read and judge' },
  { value: `${(night.tokens / 1e6).toFixed(1)} million`, name: 'tokens read and written' },
  { value: `$${night.costUsd.toFixed(2)}`, name: 'to play and judge them all, on a hosted model' },
]

/** What the whole night took. Every piece of the long line is one conversation. */
export function Cost() {
  return (
    <section className="cost" data-stage="4" data-minute="338" data-free>
      <Anchor id="cost" />
      <h2>A whole night for eleven cents</h2>
      <p className="lede soft">
        Mia’s {night.runs.length} conversations run side by side, so she waits three minutes and
        not nineteen. On your own computer, with Ollama, they cost nothing.
      </p>
      <figure>
        <div className="run">
          <p>
            <b>{minutes(IN_A_ROW)}</b> one after another
          </p>
          <div aria-hidden="true">
            {night.runs.map((run) => (
              <i
                key={run.id}
                data-met={run.ending === 'full_plan'}
                style={{ flexGrow: run.seconds }}
              />
            ))}
          </div>
        </div>
        <div className="run" data-short style={{ '--share': night.seconds / IN_A_ROW } as CSSProperties}>
          <div aria-hidden="true">
            <i data-met="true" />
          </div>
          <p>
            <b>{minutes(night.seconds)}</b> side by side
          </p>
        </div>
      </figure>
      <dl>
        {FIGURES.map(({ value, name }) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
