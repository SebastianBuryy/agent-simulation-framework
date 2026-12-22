import { Link } from '@tanstack/react-router'
import type { CSSProperties } from 'react'
import type { ActiveRun, RunSummary, SimulationDetail } from '../api/generated/types.gen'
import { percent, runNumber } from '../lib/format'
import { Shape } from './Shape'

const FEWEST_COLUMNS = 4
const MOST_COLUMNS = 12

/** One approach: its odds, and every conversation that tried it. */
export function Lane({
  strategy,
  simulation,
  active,
}: {
  strategy: string
  simulation: SimulationDetail
  active: ActiveRun[]
}) {
  const { scenario, runs_per_strategy: planned } = simulation
  const runs = simulation.runs.filter((run) => run.strategy === strategy)
  const odds = simulation.report.strategies.find((s) => s.strategy === strategy)
  const rows = scenario.limits.max_turns
  const waiting = simulation.status === 'running' ? planned - runs.length - active.length : 0
  const columns = Math.min(Math.max(planned, FEWEST_COLUMNS), MOST_COLUMNS)
  const protagonist = scenario.protagonist.name

  return (
    <section className="grid gap-x-10 gap-y-4 border-t-2 border-ink py-6 lg:grid-cols-[19rem_1fr]">
      <div>
        <h2 className="text-2xl leading-none font-bold tracking-tight">{strategy}</h2>
        {odds && odds.runs_scored > 0 ? (
          <Odds successes={odds.successes} scored={odds.runs_scored} interval={odds.interval} />
        ) : (
          <p className="mt-3">{active.length > 0 ? 'First tries under way' : 'Nothing finished yet'}</p>
        )}
      </div>
      <ul className="figures" style={{ '--columns': columns } as CSSProperties}>
        {runs
          .toSorted((a, b) => a.id.localeCompare(b.id))
          .map((run) => (
            <li key={run.id}>
              <Finished run={run} simulationId={simulation.id} protagonist={protagonist} rows={rows} />
            </li>
          ))}
        {active.map((run) => (
          <li key={run.id} className="figure" aria-label={`${strategy}, in progress`}>
            <Shape
              turns={run.turns.map((turn) => ({ speaker: turn.speaker, length: turn.text.length }))}
              protagonist={protagonist}
              rows={rows}
              className="size-full"
            />
          </li>
        ))}
        {Array.from({ length: Math.max(0, waiting) }, (_, index) => (
          <li key={index} className="figure flex justify-center opacity-25" aria-hidden="true">
            <span className="h-full w-px bg-ink" />
          </li>
        ))}
      </ul>
    </section>
  )
}

function Finished({
  run,
  simulationId,
  protagonist,
  rows,
}: {
  run: RunSummary
  simulationId: string
  protagonist: string
  rows: number
}) {
  const result = run.success ? 'goal met' : run.status === 'completed' ? 'goal not met' : 'not scored'
  return (
    <Link
      to="/simulations/$simulationId/$runId"
      params={{ simulationId, runId: run.id }}
      aria-label={`${run.strategy}, try ${runNumber(run.id)}, ${result}`}
      data-met={run.success === true}
      className="figure block transition-transform duration-200 ease-voice hover:-translate-y-1.5"
    >
      <Shape turns={run.shape} protagonist={protagonist} rows={rows} className="size-full" />
    </Link>
  )
}

function Odds({
  successes,
  scored,
  interval: [low, high],
}: {
  successes: number
  scored: number
  interval: [number, number]
}) {
  return (
    <>
      <p className="voice mt-3 text-5xl">
        {successes} of {scored}
      </p>
      <div className="relative mt-3 h-2.5 max-w-64 bg-ink/20" aria-hidden="true">
        <span
          className="absolute inset-y-0 bg-ink transition-[left,right] duration-700 ease-voice"
          style={{ left: percent(low), right: percent(1 - high) }}
        />
      </div>
      <p className="mt-2 leading-snug">
        In simulation, likely {percent(low)} to {percent(high)}
      </p>
    </>
  )
}
