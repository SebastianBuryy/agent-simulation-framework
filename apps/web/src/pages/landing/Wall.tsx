import { Link } from '@tanstack/react-router'
import type { CSSProperties } from 'react'
import type { RunSummary, SimulationDetail } from '../../api/generated/types.gen'
import { Figure } from '../../components/Figure'
import { RESULT_NAME, resultOf } from '../../lib/result'
import { runNumber } from '../../lib/format'
import { featured } from './featured'

/** Every conversation of a simulation, one row per approach, with the played one marked. */
export function Wall({ simulation }: { simulation: SimulationDetail }) {
  const { report, scenario, runs } = simulation
  return (
    <div className="space-y-10">
      {report.strategies.map(({ strategy, successes, runs_scored: scored }) => (
        <section key={strategy}>
          <div className="mb-4 flex flex-wrap items-baseline justify-between gap-x-8 gap-y-1">
            <h3 className="text-xl font-bold tracking-tight">{strategy}</h3>
            <p className="text-white/80">
              <span className="voice mr-2 text-3xl text-white">{successes}</span>
              of {scored} {featured.reached}
            </p>
          </div>
          <ul
            className="grid grid-cols-[repeat(auto-fill,minmax(2.4rem,1fr))] gap-1.5 lg:grid-cols-[repeat(var(--tries),minmax(0,1fr))]"
            style={{ '--tries': simulation.runs_per_strategy } as CSSProperties}
          >
            {runs
              .filter((run) => run.strategy === strategy)
              .toSorted((a, b) => a.id.localeCompare(b.id))
              .map((run) => (
                <li key={run.id}>
                  <Tile
                    run={run}
                    simulation={simulation}
                    you={scenario.protagonist.name}
                    rows={scenario.limits.max_turns}
                  />
                </li>
              ))}
          </ul>
        </section>
      ))}
    </div>
  )
}

function Tile({
  run,
  simulation,
  you,
  rows,
}: {
  run: RunSummary
  simulation: SimulationDetail
  you: string
  rows: number
}) {
  const isPlayed = run.id === featured.run
  const result = resultOf(run)
  return (
    <Link
      to="/simulations/$simulationId/$runId"
      params={{ simulationId: simulation.id, runId: run.id }}
      aria-label={`${run.strategy}, conversation ${runNumber(run.id)}: ${RESULT_NAME[result]}${isPlayed ? ', played above' : ''}`}
      className={`block rounded-lg px-1.5 py-2 transition-colors hover:bg-white/15 ${
        isPlayed ? 'ring-2 ring-white' : ''
      } ${result === 'met' ? 'bg-white/10' : 'opacity-45 hover:opacity-100'}`}
    >
      <Figure turns={run.shape} protagonist={you} rows={rows} isOnNavy className="h-24 lg:h-28" />
    </Link>
  )
}
