import type { SimulationDetail } from '../../api/generated/types.gen'
import { Card } from '../../components/Surface'
import { tradeoffs } from '../tradeoffs'
import { EndingBar } from './EndingBar'

/** The choice between the approaches, before anything else. */
export function Tradeoffs({ simulation }: { simulation: SimulationDetail }) {
  const rows = tradeoffs(simulation)
  if (rows.length === 0) return null
  return (
    <Card
      title={rows.length > 1 ? 'What each approach gets you' : 'What this approach gets you'}
      detail="How the conversations ended. One block is one conversation."
    >
      <ul className="divide-y divide-line">
        {rows.map(({ strategy, met, rest, parts, apart }) => (
          <li
            key={strategy}
            className="grid gap-x-8 gap-y-4 py-6 first:pt-0 last:pb-0 md:grid-cols-[15rem_minmax(0,1fr)]"
          >
            <div>
              <h3 className="text-lg leading-tight font-bold tracking-tight">{strategy}</h3>
              <p className="mt-1.5 text-sm font-semibold">{met}</p>
              {rest && <p className="mt-0.5 text-sm text-muted">{rest}</p>}
            </div>
            <div className="min-w-0">
              <EndingBar parts={parts} scored={parts.reduce((sum, part) => sum + part.count, 0)} />
              {apart.length > 0 && (
                <ul className="mt-3 space-y-1 border-l-2 border-accent pl-3 text-sm">
                  {apart.map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                </ul>
              )}
            </div>
          </li>
        ))}
      </ul>
    </Card>
  )
}
