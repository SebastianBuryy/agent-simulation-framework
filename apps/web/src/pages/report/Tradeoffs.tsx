import type { ReactNode } from 'react'
import type { SimulationDetail } from '../../api/generated/types.gen'
import { Card } from '../../components/Surface'
import { tradeoffs } from '../tradeoffs'

/** The choice between the approaches in words, before any chart. */
export function Tradeoffs({ simulation }: { simulation: SimulationDetail }) {
  const rows = tradeoffs(simulation)
  if (rows.length === 0) return null
  return (
    <Card title="What each approach gets you" detail="And what it risks, in these conversations.">
      <ul className="divide-y divide-line">
        {rows.map(({ strategy, gets, settles, risk, apart }) => (
          <li
            key={strategy}
            className="grid gap-x-8 gap-y-3 py-5 first:pt-0 last:pb-0 md:grid-cols-[12.5rem_1fr_1fr]"
          >
            <h3 className="leading-tight font-bold tracking-tight">{strategy}</h3>
            <Side label="You get">
              <p className="font-semibold">{gets}</p>
              {settles && <p>{settles}</p>}
            </Side>
            <Side label="The risk">
              <p>{risk}</p>
            </Side>
            {apart.length > 0 && (
              <div className="rounded-xl bg-sunken px-4 py-3 text-sm md:col-span-2 md:col-start-2">
                <p className="font-semibold">Clearly more often than with the others</p>
                {apart.map((line) => (
                  <p key={line}>{line}</p>
                ))}
              </div>
            )}
          </li>
        ))}
      </ul>
    </Card>
  )
}

function Side({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="text-sm">
      <p className="mb-1 text-muted">{label}</p>
      {children}
    </div>
  )
}
