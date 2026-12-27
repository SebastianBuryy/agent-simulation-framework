import { Link } from '@tanstack/react-router'
import { Pause, Play, RotateCcw } from 'lucide-react'
import { motion } from 'motion/react'
import { useEffect, useMemo, useRef } from 'react'
import type { Run, Turn } from '../../api/generated/types.gen'
import { Figure } from '../../components/Figure'
import { featured } from './featured'
import { usePlayback } from './usePlayback'

const ALREADY_THERE = 2

/** One saved conversation, played message by message and drawn as a figure while it goes. */
export function Stage({ run, you }: { run: Run; you: string }) {
  const { turns } = run
  const lengths = useMemo(() => turns.map((turn) => turn.text.length), [turns])
  const playback = usePlayback(lengths, ALREADY_THERE)
  const { shown, isTyping, isDone, isStill } = playback
  const visible = turns.slice(0, shown)
  const next = turns[shown]

  const list = useRef<HTMLOListElement>(null)
  useEffect(() => {
    // Someone who does not want motion starts at the top and scrolls.
    if (isStill) return
    list.current?.scrollTo({ top: list.current.scrollHeight, behavior: 'smooth' })
  }, [shown, isTyping, isStill])

  return (
    <div className="min-w-0">
      <div className="flex gap-6">
        <ol
          ref={list}
          tabIndex={0}
          aria-label="A simulated conversation between Mia and Leo"
          className="flex h-[27rem] min-w-0 grow flex-col gap-3 overflow-y-auto rounded-2xl py-6 pr-1 [mask-image:linear-gradient(transparent,black_3rem)] [scrollbar-width:none] sm:h-[31rem]"
        >
          {/* Keeps the first messages at the bottom, where the next ones arrive. */}
          <li aria-hidden="true" className="grow" />
          {visible.map((turn, index) => (
            <Said
              key={turn.index}
              turn={turn}
              isYou={turn.speaker === you}
              isNew={index >= ALREADY_THERE}
            />
          ))}
          {isTyping && next && <Writing isYou={next.speaker === you} />}
        </ol>
        <Figure
          turns={visible.map((turn) => ({ speaker: turn.speaker, length: turn.text.length }))}
          protagonist={you}
          rows={turns.length}
          isLive={!isStill}
          isOnNavy
          className="mb-6 h-52 w-36 shrink-0 self-end max-xl:hidden"
        />
      </div>
      <div className="mt-4 flex min-h-11 flex-wrap items-center gap-x-5 gap-y-2 text-sm">
        {!isStill && (
          <button
            type="button"
            onClick={isDone ? playback.restart : playback.toggle}
            className="flex items-center gap-2 rounded-xl border border-white/30 px-3.5 py-2 font-medium transition-colors hover:border-white hover:bg-white/10"
          >
            {isDone ? (
              <RotateCcw className="size-4" aria-hidden="true" />
            ) : playback.isPaused ? (
              <Play className="size-4 fill-current" aria-hidden="true" />
            ) : (
              <Pause className="size-4 fill-current" aria-hidden="true" />
            )}
            {isDone ? 'Play again' : playback.isPaused ? 'Play' : 'Pause'}
          </button>
        )}
        <Link
          to="/simulations/$simulationId/$runId"
          params={{ simulationId: featured.template, runId: featured.run }}
          className="rounded underline decoration-white/40 underline-offset-4 hover:decoration-white"
        >
          Read this conversation
        </Link>
      </div>
    </div>
  )
}

function Said({ turn, isYou, isNew }: { turn: Turn; isYou: boolean; isNew: boolean }) {
  return (
    <motion.li
      initial={isNew && { opacity: 0, x: isYou ? 24 : -24, y: 10 }}
      animate={{ opacity: 1, x: 0, y: 0 }}
      transition={{ duration: 0.45, ease: [0.2, 0.8, 0.2, 1] }}
      className={`max-w-[min(30rem,88%)] ${isYou ? 'self-end' : ''}`}
    >
      <p className={`mb-1 px-1 text-xs font-medium text-white/70 ${isYou ? 'text-right' : ''}`}>
        {turn.speaker}
      </p>
      <p
        className={`rounded-2xl px-4 py-3 text-[0.95rem] leading-relaxed text-ink ${
          isYou ? 'rounded-br-md bg-white' : 'rounded-bl-md bg-accent-light'
        }`}
      >
        {turn.text}
      </p>
    </motion.li>
  )
}

function Writing({ isYou }: { isYou: boolean }) {
  return (
    <li
      aria-hidden="true"
      className={`flex w-fit gap-1.5 rounded-2xl px-4 py-3.5 ${isYou ? 'self-end bg-white' : 'bg-accent-light'}`}
    >
      {[0, 1, 2].map((dot) => (
        <span
          key={dot}
          className="size-2 rounded-full bg-ink/60 [animation:typing_1.2s_infinite]"
          style={{ animationDelay: `${dot * 0.15}s` }}
        />
      ))}
    </li>
  )
}
