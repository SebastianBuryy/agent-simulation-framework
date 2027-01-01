import { useInView } from 'motion/react'
import { useRef } from 'react'
import { night } from './night'

const WIDTH = 1000
const HEIGHT = 300
const MIDDLE = HEIGHT / 2

/** All conversations of the night, and the one that they were for. */
export function Gathering() {
  const box = useRef<HTMLDivElement>(null)
  const isSeen = useInView(box, { once: true, amount: 0.4 })
  const { runs } = night
  return (
    <div className="gathering" ref={box} data-seen={isSeen}>
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} preserveAspectRatio="none" aria-hidden="true">
        {runs.map((run, i) => {
          const start = ((i + 0.5) / runs.length) * HEIGHT
          const bend = 260 + ((i * 37) % 11) * 16
          return (
            <path
              key={run.id}
              d={`M0 ${start} C${bend} ${start} ${bend + 60} ${MIDDLE} 720 ${MIDDLE}`}
              data-met={run.ending === 'full_plan'}
            />
          )
        })}
        <path className="real" d={`M700 ${MIDDLE} H${WIDTH}`} />
      </svg>
      <p>{runs.length} times tonight</p>
      <p>Once today</p>
    </div>
  )
}
