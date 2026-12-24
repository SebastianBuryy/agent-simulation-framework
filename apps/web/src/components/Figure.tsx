import type { CSSProperties } from 'react'
import type { TurnMark } from '../api/generated/types.gen'

/** A message this long or longer fills its half of the figure. */
const LONGEST = 400

/**
 * A conversation drawn as a figure, read from top to bottom. The user's messages reach left
 * of the spine and the other side's reach right, each as long as what was said.
 */
export function Figure({
  turns,
  protagonist,
  rows,
  isLive = false,
  isOnNavy = false,
  className = '',
}: {
  turns: TurnMark[]
  protagonist: string
  /** Reserves height for this many messages, so that figures line up. */
  rows: number
  /** Grows each bar as it appears and shows that the next one is on its way. */
  isLive?: boolean
  isOnNavy?: boolean
  className?: string
}) {
  const spoken = turns.filter((turn) => turn.speaker !== 'system')
  const count = Math.max(rows, spoken.length)
  return (
    <span
      aria-hidden="true"
      className={`grid ${className}`}
      style={{ gridTemplateRows: `repeat(${count}, 1fr)` }}
    >
      {spoken.map((turn, index) => (
        <Bar
          key={index}
          turn={turn}
          isYou={turn.speaker === protagonist}
          isOnNavy={isOnNavy}
          className={isLive ? '[animation:speak_500ms_var(--ease-out-soft)]' : ''}
        />
      ))}
      {isLive && spoken.length < count && (
        <span className="drawn h-[68%] w-1.5 animate-pulse justify-self-center rounded-full bg-accent" />
      )}
    </span>
  )
}

export function Bar({
  turn,
  isYou,
  isOnNavy = false,
  className = '',
}: {
  turn: TurnMark
  isYou: boolean
  isOnNavy?: boolean
  className?: string
}) {
  const share = Math.max(0.08, Math.min(1, turn.length / LONGEST)) * 50
  const place: CSSProperties = isYou
    ? { marginLeft: `${50 - share}%`, transformOrigin: 'right' }
    : { marginLeft: '50%', transformOrigin: 'left' }
  const fill = isYou
    ? isOnNavy
      ? 'bg-white rounded-l-full'
      : 'bg-ink rounded-l-full'
    : isOnNavy
      ? 'bg-accent-light rounded-r-full'
      : 'bg-accent rounded-r-full'
  return (
    <span className={`drawn h-[68%] ${fill} ${className}`} style={{ width: `${share}%`, ...place }} />
  )
}
