import { Link } from '@tanstack/react-router'
import { Pause, Play, RotateCcw } from 'lucide-react'
import { useInView, useReducedMotion } from 'motion/react'
import { useMemo, useRef } from 'react'
import { Anchor } from './Anchor'
import { night } from './night'
import { subtitles } from './subtitles'
import { usePlayback } from './usePlayback'

/** What each message changes, in the same order as the messages. */
const STATES = [
  { title: 'Mia asks', detail: 'She brings up the money, and wants dates on it.' },
  { title: 'Leo holds out', detail: 'He gives the reason he can say out loud.' },
  { title: '2 of 3 points', detail: 'She takes in his reason and answers it.' },
  { title: 'Leo still holds out', detail: 'Something is worrying him, and he hints at it.' },
  { title: '4 points, and he needed 3', detail: 'She takes in the worry and makes it smaller.' },
  { title: 'Leo agrees', detail: '150 a month until all 600 are back.' },
]
const LINES = subtitles(night.messages)
const TEXTS = LINES.map(({ text }) => text)

export function Conversation() {
  const stage = useRef<HTMLDivElement>(null)
  const isInView = useInView(stage, { amount: 0.6 })
  const isStill = useReducedMotion() ?? false
  const { line, isPlaying, isOver, goTo, toggle } = usePlayback(TEXTS, { isInView, isStill })
  const now = LINES[line] ?? { message: 0, text: '', end: 0 }
  const state = STATES[now.message]
  const starts = useMemo(
    () => night.messages.map((_, i) => LINES.findIndex(({ message }) => message === i)),
    [],
  )
  const Icon = isOver ? RotateCcw : isPlaying ? Pause : Play

  return (
    <section className="one" data-stage="1" data-minute="14">
      <Anchor id="one" />
      <div className="pin" ref={stage}>
        <h2>Mia wants her 600 pounds back.</h2>
        <ol className="sr-only">
          {night.messages.map(({ speaker, text }) => (
            <li key={text}>
              {speaker}: {text}
            </li>
          ))}
        </ol>
        <div className="film" aria-hidden="true">
          {/* Mia speaks above the string and Leo below it, on the side that their waves go to. */}
          {[0, 1].map((side) => {
            // What the other one said last stays, but fainter.
            const shown = LINES.slice(0, line + 1).findLast(({ message }) => message % 2 === side)
            return (
              <div key={side} className="line" data-side={side} data-now={shown === now}>
                {shown && (
                  <div key={shown.end}>
                    <b>{night.messages[shown.message]?.speaker}</b>
                    <p>{shown.text}</p>
                  </div>
                )}
              </div>
            )
          })}
          <div className="solo" data-sky="solo" data-spoken={now.end} />
        </div>
        <div className="film-end">
          <p className="state" key={now.message}>
            <strong>{state?.title}</strong> <span className="soft">{state?.detail}</span>
          </p>
          <div className="controls">
            <button type="button" className="pill quiet" onClick={toggle}>
              <Icon aria-hidden="true" />
              {isOver ? 'Play again' : isPlaying ? 'Pause' : 'Play'}
            </button>
            <div className="marks">
              {night.messages.map(({ speaker, text }, i) => (
                <button
                  key={text}
                  type="button"
                  aria-label={`Message ${i + 1}, ${speaker}`}
                  aria-current={i === now.message ? 'step' : undefined}
                  data-said={i <= now.message}
                  onClick={() => goTo(starts[i] ?? 0)}
                />
              ))}
            </div>
            <Link
              className="text-link"
              to="/simulations/$simulationId/$runId"
              params={{ simulationId: night.simulation, runId: night.played }}
            >
              Read the full conversation
            </Link>
          </div>
        </div>
      </div>
    </section>
  )
}
