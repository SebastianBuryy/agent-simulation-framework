import type { SimulationDetail } from '../../api/generated/types.gen'
import { Card } from '../../components/Surface'
import { words } from '../../lib/format'
import { mainOutcome, parts } from '../tradeoffs'
import { EndingBar } from './EndingBar'

/** How the conversations of each approach were left. */
export function Endings({ simulation }: { simulation: SimulationDetail }) {
  const all = simulation.scenario.outcomes.filter((outcome) => outcome.type === 'category')
  // The main one is already at the top of the report.
  const others = all.filter((outcome) => outcome !== mainOutcome(simulation))
  const outcomes = others.length > 0 ? others : all
  return (
    <div className={`grid gap-6 ${outcomes.length > 1 ? 'lg:grid-cols-2' : ''}`}>
      {outcomes.map(({ name, categories }) => (
        <Card key={name} title={words(name)}>
          <ul className="space-y-6">
            {simulation.report.strategies.map(({ strategy, runs_scored: scored, categorical }) => (
              <li key={strategy}>
                <p className="mb-2.5 font-semibold">{strategy}</p>
                <EndingBar
                  parts={parts(categories ?? [], (value) => categorical[name]?.[value] ?? 0)}
                  scored={scored}
                />
              </li>
            ))}
          </ul>
        </Card>
      ))}
    </div>
  )
}
