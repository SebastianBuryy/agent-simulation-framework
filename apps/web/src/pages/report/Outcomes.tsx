import { useState } from 'react'
import type { SimulationDetail } from '../../api/generated/types.gen'
import { Segmented, Tip } from '../../components/Controls'
import { Card } from '../../components/Surface'
import { percent, words } from '../../lib/format'

/** In a fixed order, so that an outcome keeps its colour across approaches. */
const FILLS = ['bg-cat-1', 'bg-cat-2', 'bg-cat-3', 'bg-cat-4', 'bg-cat-5']
const OTHER = 'bg-unmet'

/** How the conversations of each approach were left, for one outcome at a time. */
export function Outcomes({ simulation }: { simulation: SimulationDetail }) {
  const { scenario, report } = simulation
  const outcomes = scenario.outcomes.filter((outcome) => outcome.type === 'category')
  const [chosen, setChosen] = useState(outcomes[0]?.name)
  const outcome = outcomes.find((o) => o.name === chosen)
  if (!outcome) return null

  const categories = outcome.categories ?? []
  const fill = (value: string) => FILLS[categories.indexOf(value)] ?? OTHER
  const count = (strategy: (typeof report.strategies)[number], value: string) =>
    strategy.categorical[outcome.name]?.[value] ?? 0
  const seen = categories.filter((value) => report.strategies.some((s) => count(s, value) > 0))
  return (
    <Card
      title="How they ended"
      detail="Share of conversations with each ending."
      action={
        outcomes.length > 1 && (
          <Segmented
            label="Outcome"
            value={outcome.name}
            options={outcomes.map(({ name }) => ({ value: name, label: words(name) }))}
            onChange={setChosen}
          />
        )
      }
    >
      <ul className="mb-5 flex flex-wrap gap-x-5 gap-y-2 text-sm">
        {seen.map((value) => (
          <li key={value} className="flex items-center gap-2">
            <span className={`size-3 rounded ${fill(value)}`} aria-hidden="true" />
            {words(value)}
          </li>
        ))}
      </ul>
      <ul className="space-y-5">
        {report.strategies.map((s) => (
          <li key={s.strategy}>
            <p className="mb-2 font-medium">{s.strategy}</p>
            <div className="flex h-8 gap-0.5 overflow-hidden rounded-lg bg-sunken">
              {seen
                .filter((value) => count(s, value) > 0)
                .map((value) => {
                  const text = `${words(value)}: ${count(s, value)} of ${s.runs_scored}, ${percent(count(s, value) / s.runs_scored)}`
                  return (
                    <Tip key={value} content={text}>
                      <span
                        role="img"
                        tabIndex={0}
                        aria-label={`${s.strategy}, ${text}`}
                        className={`grid place-items-center rounded-sm transition hover:brightness-105 focus-visible:-outline-offset-4 ${fill(value)}`}
                        style={{ flexGrow: count(s, value), flexBasis: 0 }}
                      >
                        <span className="rounded bg-white px-1.5 text-xs font-semibold tabular-nums">
                          {count(s, value)}
                        </span>
                      </span>
                    </Tip>
                  )
                })}
            </div>
          </li>
        ))}
      </ul>
    </Card>
  )
}
