import { useInView } from 'motion/react'
import { type CSSProperties, useRef } from 'react'
import { Anchor } from './Anchor'
import { night } from './night'
import { type Bar, lanesOf, recording } from './waves'

const minutes = (seconds: number) => `${Math.floor(seconds / 60)} min ${seconds % 60} s`
const count = (n: number) => n.toLocaleString('en')

const IN_A_ROW = Math.round(night.runs.reduce((total, run) => total + run.seconds, 0))
/** How many conversations ran at the same time, on average. */
const AT_ONCE = Math.round(IN_A_ROW / night.seconds)
const MESSAGES = night.runs.reduce((total, run) => total + run.swings.length, 0)
const BARS = recording(night.runs)
const LANES = lanesOf(BARS, AT_ONCE)
const LANE_LENGTH = LANES[0]?.length ?? 1

const FIGURES = [
  { value: count(MESSAGES), name: 'messages spoken' },
  { value: count(night.calls), name: 'model calls to speak, read and judge' },
  { value: `${(night.tokens / 1e6).toFixed(1)} million`, name: 'tokens read and written' },
  { value: `$${night.costUsd.toFixed(2)}`, name: 'to play and judge them all, on a hosted model' },
]

/** A faint wave, and a bright one that plays over it. */
function Wave({ bars, length = bars.length }: { bars: Bar[]; length?: number }) {
  const draw = (isMet: boolean) =>
    bars
      .map((bar, i) =>
        bar.isMet === isMet ? `M${i + 0.5} ${50 - bar.height * 46}V${50 + bar.height * 46}` : '',
      )
      .join('')
  const paths = [
    <path key="met" d={draw(true)} data-met />,
    <path key="missed" d={draw(false)} />,
  ]
  return (
    <div className="wave">
      {['faint', 'bright'].map((layer) => (
        <svg
          key={layer}
          className={layer}
          viewBox={`0 0 ${length} 100`}
          preserveAspectRatio="none"
        >
          {paths}
        </svg>
      ))}
    </div>
  )
}

/** What the whole night took, as two recordings that start at the same moment. */
export function Cost() {
  const race = useRef<HTMLDivElement>(null)
  const isSeen = useInView(race, { once: true, amount: 0.5 })
  return (
    <section className="cost" data-stage="4" data-minute="338" data-free>
      <Anchor id="cost" />
      <h2>A whole night for eleven cents</h2>
      <p className="lede soft">
        Mia’s {night.runs.length} conversations run side by side, so she waits three minutes and not
        nineteen. On your own computer, with Ollama, they cost nothing.
      </p>
      <div
        className="race"
        ref={race}
        data-seen={isSeen}
        style={{ '--share': LANE_LENGTH / BARS.length } as CSSProperties}
      >
        <div className="together">
          <div aria-hidden="true">
            {LANES.map((lane, i) => (
              <Wave key={i} bars={lane} length={LANE_LENGTH} />
            ))}
          </div>
          <p>
            <b>{minutes(night.seconds)}</b>
            <span>side by side, about {AT_ONCE} at a time</span>
          </p>
        </div>
        <div className="alone">
          <p>
            <b>{minutes(IN_A_ROW)}</b>
            <span>one after another</span>
          </p>
          <div aria-hidden="true">
            <Wave bars={BARS} />
          </div>
        </div>
      </div>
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
