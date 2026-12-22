import { motion } from 'motion/react'
import type { ReactNode } from 'react'
import type { Turn } from '../api/generated/types.gen'
import { Avatar } from './Surface'

/** One message, floating in from the side of whoever said it. */
export function Bubble({
  turn,
  isYou,
  text,
  isMarked = false,
  isNew = true,
  children,
}: {
  turn: Turn
  isYou: boolean
  /** Replaces the plain text, for example to highlight part of it. */
  text?: ReactNode
  isMarked?: boolean
  /** Whether the message is arriving now, rather than already being there. */
  isNew?: boolean
  children?: ReactNode
}) {
  if (turn.speaker === 'system') {
    return (
      <li className="flex items-center gap-3 py-1 text-center text-sm text-muted before:h-px before:grow before:bg-line after:h-px after:grow after:bg-line">
        {turn.text}
      </li>
    )
  }
  const look = isYou
    ? 'brand-gradient rounded-br-md text-white'
    : 'rounded-bl-md bg-sunken text-ink'
  return (
    <motion.li
      layout="position"
      initial={isNew && { opacity: 0, x: isYou ? 28 : -28, y: 10 }}
      animate={{ opacity: 1, x: 0, y: 0 }}
      transition={{ duration: 0.4, ease: [0.2, 0.8, 0.2, 1] }}
      className={`flex items-end gap-2.5 ${isYou ? 'flex-row-reverse' : ''}`}
    >
      <Avatar name={turn.speaker} isYou={isYou} />
      <div className={`max-w-[min(34rem,82%)] ${isYou ? 'text-right' : ''}`}>
        <p className="mb-1 px-1 text-xs font-medium text-muted">{turn.speaker}</p>
        <p
          className={`rounded-2xl px-4 py-2.5 text-left leading-relaxed ${look} ${
            isMarked ? 'ring-2 ring-cat-3 ring-offset-2' : ''
          }`}
        >
          {text ?? turn.text}
        </p>
        {children}
      </div>
    </motion.li>
  )
}

export function Typing() {
  return (
    <li className="flex w-fit gap-1.5 rounded-2xl bg-sunken px-4 py-3.5" aria-label="Writing">
      {[0, 1, 2].map((dot) => (
        <span
          key={dot}
          className="size-2 rounded-full bg-muted [animation:typing_1.2s_infinite]"
          style={{ animationDelay: `${dot * 0.15}s` }}
        />
      ))}
    </li>
  )
}
