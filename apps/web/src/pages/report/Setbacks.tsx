import { Link } from '@tanstack/react-router'
import type { SimulationDetail } from '../../api/generated/types.gen'
import { Card } from '../../components/Surface'
import { cutOff, setbacks } from '../results'

const MOST = 3

/** What decided the conversations that missed the goal, for each approach. */
export function Setbacks({ simulation }: { simulation: SimulationDetail }) {
  const columns = simulation.report.strategies
    .map(({ strategy, runs_scored: scored, successes }) => ({
      strategy,
      missed: scored - successes,
      scored,
      runs: setbacks(simulation.runs.filter((run) => run.strategy === strategy)).slice(0, MOST),
    }))
    .filter(({ runs }) => runs.length > 0)
  const unsettled = cutOff(simulation)
  if (columns.length === 0) return null
  return (
    <Card
      title="Where it went wrong"
      detail="What decided some of the conversations that missed the goal. Click one to read it."
    >
      {unsettled && (
        <p className="mb-6 rounded-xl bg-sunken px-4 py-3 text-sm">{unsettled}</p>
      )}
      <div className="grid gap-x-10 gap-y-8 md:grid-cols-[repeat(auto-fit,minmax(14rem,1fr))]">
        {columns.map(({ strategy, missed, scored, runs }) => (
          <section key={strategy}>
            <h3 className="font-semibold">{strategy}</h3>
            <p className="text-sm text-muted">
              {missed} of {scored} missed the goal
            </p>
            <ul className="-mx-3 mt-2 divide-y divide-line">
              {runs.map((run) => (
                <li key={run.id}>
                  <Link
                    to="/simulations/$simulationId/$runId"
                    params={{ simulationId: simulation.id, runId: run.id }}
                    className="block rounded-xl px-3 py-3 text-sm leading-relaxed transition-colors hover:bg-sunken"
                  >
                    {run.turning_line.reason}
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </Card>
  )
}
