import type { TurnMark } from '../api/generated/types.gen'

const SPINE = 50
const LONGEST = 400
const ROW = 6
const BAR = 4.2

/**
 * A conversation drawn as a figure: the user's lines reach left of the spine and the
 * other side's reach right, each as long as what was said.
 */
export function Shape({
  turns,
  protagonist,
  rows,
  className,
}: {
  turns: TurnMark[]
  protagonist: string
  /** Reserves height for this many turns, so that figures line up. */
  rows?: number
  className?: string
}) {
  const spoken = turns.filter((turn) => turn.speaker !== 'system')
  const height = Math.max(rows ?? spoken.length, 1) * ROW
  return (
    <svg
      viewBox={`0 0 100 ${height}`}
      className={className}
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      {spoken.map((turn, index) => {
        const width = Math.max(4, Math.min(1, turn.length / LONGEST) * SPINE)
        const isYou = turn.speaker === protagonist
        return (
          <rect
            key={index}
            className="shape-bar"
            x={isYou ? SPINE - width : SPINE}
            y={index * ROW}
            width={width}
            height={BAR}
            fill={isYou ? 'var(--you)' : 'var(--them)'}
          />
        )
      })}
    </svg>
  )
}
