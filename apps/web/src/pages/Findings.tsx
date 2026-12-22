import { Link } from '@tanstack/react-router'
import type { RunSummary, SimulationDetail } from '../api/generated/types.gen'
import { runNumber } from '../lib/format'
import { Endings } from './Endings'

/** Failed conversations quoted per approach before the rest are folded away. */
const QUOTED = 2

/** What the finished conversations have in common. */
export function Findings({ simulation }: { simulation: SimulationDetail }) {
  const { report, runs } = simulation
  if (simulation.runs_finished === 0) return null
  const failures = report.strategies
    .map(({ strategy }) => ({
      strategy,
      runs: runs.filter((r) => r.strategy === strategy && r.success === false && r.turning_line),
    }))
    .filter((group) => group.runs.length > 0)
  const objections = report.strategies.filter((s) => s.top_objections.length > 0)

  return (
    <>
      {report.comparison_note && (
        <p className="page max-w-[34ch] py-24 text-3xl leading-tight font-semibold tracking-tight text-pretty sm:text-5xl sm:leading-tight">
          {report.comparison_note}
        </p>
      )}

      {failures.length > 0 && (
        <section className="page pb-28">
          <h2 className="voice text-6xl sm:text-8xl">Where it slipped</h2>
          {failures.map((group) => (
            <Slips key={group.strategy} simulation={simulation} {...group} />
          ))}
        </section>
      )}

      <Endings simulation={simulation} />

      {objections.length > 0 && (
        <section className="page py-28">
          <h2 className="voice text-6xl sm:text-8xl">What they pushed back on</h2>
          <div className="mt-14 gap-x-16 md:columns-2">
            {objections.map(({ strategy, top_objections }) => (
              <div key={strategy} className="mb-12 break-inside-avoid">
                <h3 className="text-2xl font-bold tracking-tight">{strategy}</h3>
                <ul className="mt-3 space-y-3 text-lg leading-snug">
                  {top_objections.map(([text, count]) => (
                    <li key={text} className="max-w-[52ch]">
                      {text}
                      {count > 1 && <strong> {count} times</strong>}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </section>
      )}
    </>
  )
}

function Slips({
  strategy,
  runs,
  simulation,
}: {
  strategy: string
  runs: RunSummary[]
  simulation: SimulationDetail
}) {
  const quote = (run: RunSummary) => <Slip key={run.id} run={run} simulation={simulation} />
  const folded = runs.slice(QUOTED)
  return (
    <section className="mt-16 grid gap-x-10 gap-y-6 lg:grid-cols-[19rem_1fr]">
      <h3 className="text-2xl leading-none font-bold tracking-tight">{strategy}</h3>
      <div className="space-y-12">
        {runs.slice(0, QUOTED).map(quote)}
        {folded.length > 0 && (
          <details>
            <summary className="w-fit text-lg font-semibold underline underline-offset-4">
              {folded.length} more
            </summary>
            <div className="mt-10 space-y-12">{folded.map(quote)}</div>
          </details>
        )}
      </div>
    </section>
  )
}

/** The line on which one conversation turned, in the words that were said. */
function Slip({ run, simulation }: { run: RunSummary; simulation: SimulationDetail }) {
  if (!run.turning_line) return null
  const { speaker, text, reason } = run.turning_line
  const isYou = speaker === simulation.scenario.protagonist.name
  return (
    <figure className="max-w-[60ch]">
      <blockquote
        className={`line-clamp-5 text-2xl leading-snug font-medium tracking-tight sm:text-3xl sm:leading-snug ${isYou ? '' : 'text-them'}`}
      >
        “{text}”
      </blockquote>
      <figcaption className="mt-4 text-lg leading-snug">
        <strong>{speaker}.</strong> {reason}{' '}
        <Link
          to="/simulations/$simulationId/$runId"
          params={{ simulationId: simulation.id, runId: run.id }}
          className="quiet-link font-semibold whitespace-nowrap"
        >
          Read try {runNumber(run.id)}
        </Link>
      </figcaption>
    </figure>
  )
}
