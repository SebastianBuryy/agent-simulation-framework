import type { SimulationDetail } from '../api/generated/types.gen'
import { words } from '../lib/format'

/** One fill per category value, in order. They stay apart in greyscale too. */
const FILLS = [
  'bg-ink',
  'bg-them',
  'bg-ink/45',
  'border-2 border-ink',
  'border-2 border-them',
  'bg-ink/15',
]

/** How the conversations of each approach ended, one block per conversation. */
export function Endings({ simulation }: { simulation: SimulationDetail }) {
  const outcomes = simulation.scenario.outcomes.filter((outcome) => outcome.type === 'category')
  if (outcomes.length === 0) return null
  return (
    <section data-scene={simulation.template_id} className="page py-20">
      <h2 className="voice text-6xl sm:text-8xl">How they ended</h2>
      <div className="mt-14 grid gap-x-20 gap-y-16 lg:grid-cols-2">
        {outcomes.map(({ name }) => (
          <Outcome key={name} name={name} simulation={simulation} />
        ))}
      </div>
    </section>
  )
}

function Outcome({ name, simulation }: { name: string; simulation: SimulationDetail }) {
  const { strategies } = simulation.report
  const seen = [...new Set(strategies.flatMap((s) => Object.keys(s.categorical[name] ?? {})))]
  const fill = (value: string) => FILLS[seen.indexOf(value) % FILLS.length]
  return (
    <section>
      <h3 className="text-3xl font-bold tracking-tight">{words(name)}</h3>
      <dl className="mt-6 space-y-6">
        {strategies.map(({ strategy, categorical }) => {
          const counts = seen
            .map((value) => ({ value, count: categorical[name]?.[value] ?? 0 }))
            .filter(({ count }) => count > 0)
          return (
            <div key={strategy}>
              <dt className="font-semibold">{strategy}</dt>
              <dd>
                <span className="my-2 flex h-9 gap-1" aria-hidden="true">
                  {counts.flatMap(({ value, count }) =>
                    Array.from({ length: count }, (_, index) => (
                      <span key={`${value}${index}`} className={`grow basis-0 ${fill(value)}`} />
                    )),
                  )}
                </span>
                <span className="flex flex-wrap gap-x-5">
                  {counts.map(({ value, count }) => (
                    <span key={value} className="flex items-center gap-2">
                      <span className={`size-3 ${fill(value)}`} aria-hidden="true" />
                      {count} {words(value).toLowerCase()}
                    </span>
                  ))}
                </span>
              </dd>
            </div>
          )
        })}
      </dl>
    </section>
  )
}
