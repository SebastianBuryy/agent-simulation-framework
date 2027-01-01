import { Link } from '@tanstack/react-router'
import { type CSSProperties, type KeyboardEvent, useState } from 'react'
import { Anchor } from './Anchor'
import { ENDINGS, night, type NightRun } from './night'

const MOVES: Record<string, (at: number, count: number) => number> = {
  ArrowLeft: (at) => at - 1,
  ArrowRight: (at) => at + 1,
  Home: () => 0,
  End: (_, count) => count - 1,
}

type GroupProps = { approach: number; picked?: NightRun; onPick: (run?: NightRun) => void }

/** One approach. Its strings are drawn by the sky, and each has a button over it. */
function Group({ approach, picked, onPick }: GroupProps) {
  const [reachable, setReachable] = useState(0)
  const result = night.approaches[approach]
  const runs = night.runs.filter((run) => run.approach === approach)
  const at = picked ? runs.indexOf(picked) : -1

  const move = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'Escape') onPick(undefined)
    const to = MOVES[event.key]?.(reachable, runs.length)
    if (to === undefined) return
    event.preventDefault()
    event.currentTarget.querySelectorAll('button')[to]?.focus()
  }

  return (
    <div className="group">
      <div>
        <h3>{result?.name}</h3>
        <p className="count">
          {result?.met} <small>of {result?.of}</small>
        </p>
      </div>
      <div
        className="columns"
        role="toolbar"
        aria-label={`${result?.name}, ${runs.length} conversations`}
        data-sky="group"
        onKeyDown={move}
        onPointerLeave={(event) => event.pointerType === 'mouse' && onPick(undefined)}
      >
        {runs.map((run, i) => (
          <button
            key={run.id}
            type="button"
            tabIndex={i === reachable ? 0 : -1}
            data-met={run.ending === 'full_plan'}
            data-picked={run === picked}
            aria-label={`${ENDINGS[run.ending]}. Leo: ${run.quote}`}
            onFocus={() => {
              setReachable(i)
              onPick(run)
            }}
            onBlur={() => onPick(undefined)}
            onPointerEnter={() => onPick(run)}
            onClick={() => onPick(run)}
          />
        ))}
        {picked && at >= 0 && (
          <div
            className="peek"
            aria-hidden="true"
            data-met={picked.ending === 'full_plan'}
            style={{ '--at': (at + 0.5) / runs.length } as CSSProperties}
          >
            <b>
              {ENDINGS[picked.ending]}, after {picked.swings.length} messages
            </b>
            Leo: “{picked.quote}”
          </div>
        )}
      </div>
    </div>
  )
}

export function Results() {
  const [picked, setPicked] = useState<NightRun>()
  const index = picked ? night.runs.indexOf(picked) : -1
  return (
    <section
      className="all"
      data-stage="2"
      data-minute="132"
      data-sky="results"
      data-picked={index}
    >
      <Anchor id="all" />
      <div className="pin">
        <div className="all-top">
          <h2>That was one of {night.runs.length}.</h2>
          <p className="soft">
            Three ways to ask, 22 times each, and a different Leo every time. Each string is one
            conversation: her messages swing left, his swing right. The warm ones ended with a plan
            for all 600 pounds.
          </p>
        </div>
        {night.approaches.map(({ name }, i) => (
          <Group key={name} approach={i} picked={picked} onPick={setPicked} />
        ))}
        <p className="note">
          <span className="soft">
            The leads are too small to be sure of in simulation. More conversations would separate
            them.
          </span>{' '}
          <Link
            className="text-link"
            to="/simulations/$simulationId"
            params={{ simulationId: night.simulation }}
          >
            Open the full report
          </Link>
        </p>
      </div>
    </section>
  )
}
