import type { Report } from '../../api/generated/types.gen'
import { Tip } from '../../components/Controls'
import { Card } from '../../components/Surface'
import { percent } from '../../lib/format'

/** Success rate per approach, with the range the true rate is likely to be in. */
export function SuccessRates({
  report,
  selected,
  onSelect,
}: {
  report: Report
  selected: string
  onSelect: (strategy: string) => void
}) {
  return (
    <Card
      title="How often each approach worked"
      detail="The bar is the result in simulation. The line is the 95% interval. Click a row to filter the charts below."
    >
      <ul className="space-y-1">
        {report.strategies.map((s) => {
          const [low, high] = s.interval
          const rate = s.success_rate ?? 0
          return (
            <li key={s.strategy}>
              <Tip
                content={
                  <>
                    <strong>{s.strategy}</strong>
                    <br />
                    Goal met in {s.successes} of {s.runs_scored}. The rate in simulation is likely
                    between {percent(low)} and {percent(high)}.
                  </>
                }
              >
                <button
                  type="button"
                  aria-pressed={selected === s.strategy}
                  onClick={() => {
                    onSelect(s.strategy)
                  }}
                  className="-mx-3 block w-[calc(100%+1.5rem)] rounded-xl px-3 py-3 text-left transition-colors hover:bg-sunken aria-pressed:bg-brand-soft"
                >
                  <span className="flex items-baseline justify-between gap-4">
                    <span className="font-medium">{s.strategy}</span>
                    <span className="tabular-nums">
                      <strong className="font-semibold">{percent(rate)}</strong>
                      <span className="ml-2 text-sm text-muted">
                        {s.successes} of {s.runs_scored}
                      </span>
                    </span>
                  </span>
                  <span className="relative mt-2.5 block h-3 rounded-full bg-line">
                    <span
                      className="absolute inset-y-0 left-0 rounded-full bg-met transition-[width] duration-700 ease-out-soft"
                      style={{ width: percent(rate) }}
                    />
                    <span
                      className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-ink before:absolute before:-top-1.5 before:left-0 before:h-3.5 before:w-0.5 before:bg-ink after:absolute after:-top-1.5 after:right-0 after:h-3.5 after:w-0.5 after:bg-ink"
                      style={{ left: percent(low), right: percent(1 - high) }}
                    />
                  </span>
                </button>
              </Tip>
            </li>
          )
        })}
      </ul>
      <div className="mt-2 flex justify-between text-xs text-muted tabular-nums" aria-hidden="true">
        {[0, 25, 50, 75, 100].map((tick) => (
          <span key={tick}>{tick}%</span>
        ))}
      </div>
    </Card>
  )
}
