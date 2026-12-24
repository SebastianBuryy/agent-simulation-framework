import type { SimulationDetail, StrategyReport } from '../../api/generated/types.gen'
import { Tip } from '../../components/Controls'
import { Card } from '../../components/Surface'
import { percent, words } from '../../lib/format'

/** By the outcome's place in the scenario, so that it looks the same for every approach. */
const FILLS = [
  'bg-ink',
  'bg-accent',
  'bg-unmet',
  'bg-tint border-2 border-accent',
  'border-2 border-ink',
]

/** How the conversations of each approach were left, one block per conversation. */
export function Endings({ simulation }: { simulation: SimulationDetail }) {
  const outcomes = simulation.scenario.outcomes.filter((outcome) => outcome.type === 'category')
  return (
    <div className={`grid gap-6 ${outcomes.length > 1 ? 'lg:grid-cols-2' : ''}`}>
      {outcomes.map(({ name, categories }) => (
        <Card key={name} title={words(name)}>
          <ul className="space-y-6">
            {simulation.report.strategies.map((strategy) => (
              <Row
                key={strategy.strategy}
                strategy={strategy}
                counts={strategy.categorical[name] ?? {}}
                categories={categories ?? []}
              />
            ))}
          </ul>
        </Card>
      ))}
    </div>
  )
}

function Row({
  strategy: { strategy, runs_scored: scored },
  counts,
  categories,
}: {
  strategy: StrategyReport
  counts: Record<string, number>
  categories: string[]
}) {
  const seen = categories
    .map((value, index) => ({
      label: words(value),
      count: counts[value] ?? 0,
      fill: FILLS[index % FILLS.length] ?? '',
    }))
    .filter(({ count }) => count > 0)
  return (
    <li>
      <p className="font-semibold">{strategy}</p>
      <div className="my-2.5 flex h-10 gap-1" aria-hidden="true">
        {seen.map(({ label, count, fill }) => (
          <Tip key={label} content={`${label}: ${count} of ${scored}, ${percent(count / scored)}`}>
            <span className="group flex gap-1" style={{ flexGrow: count, flexBasis: 0 }}>
              {Array.from({ length: count }, (_, index) => (
                <span
                  key={index}
                  className={`drawn grow basis-0 rounded-md transition group-hover:-translate-y-0.5 ${fill}`}
                />
              ))}
            </span>
          </Tip>
        ))}
      </div>
      <p className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
        {seen.map(({ label, count, fill }) => (
          <span key={label} className="flex items-center gap-2">
            <span className={`drawn size-3 rounded-[4px] ${fill}`} aria-hidden="true" />
            {count} {label.toLowerCase()}
          </span>
        ))}
      </p>
    </li>
  )
}
