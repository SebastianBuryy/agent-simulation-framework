import type { RunSummary, SimulationDetail } from '../../api/generated/types.gen'
import { Card } from '../../components/Surface'
import { mean, niceTicks, stackDots, targetFor } from '../../lib/chart'
import { words } from '../../lib/format'
import { ResultLegend, RunDot } from './RunDot'

/** The height of a dot, and the furthest a stack may reach from the centre line. */
const DOT_REM = 0.95
const MOST_REM = 3.2

/** Every conversation's value for a number outcome, one row per approach. */
export function Distribution({
  outcome,
  simulation,
  runs,
}: {
  outcome: string
  simulation: SimulationDetail
  runs: RunSummary[]
}) {
  const target = targetFor(simulation.scenario, outcome)
  const valueOf = (run: RunSummary) => Number(run.outcome_values[outcome])
  const known = runs.filter((run) => typeof run.outcome_values[outcome] === 'number')
  const values = known.map(valueOf)
  const ticks = niceTicks(Math.min(0, ...values), Math.max(target ?? 1, ...values))
  const min = ticks[0] ?? 0
  const max = ticks.at(-1) ?? 1
  const left = (value: number) => `${((value - min) / (max - min)) * 100}%`
  const strategies = simulation.report.strategies
    .map((s) => s.strategy)
    .filter((name) => known.some((run) => run.strategy === name))
  return (
    <Card
      title={words(outcome)}
      detail={
        target === undefined
          ? 'One dot is one conversation.'
          : `One dot is one conversation. The dashed line is your goal of ${target}.`
      }
      action={<ResultLegend hasCompromise={simulation.scenario.compromise !== null} />}
    >
      <ul className="space-y-4">
        {strategies.map((strategy) => {
          const own = known.filter((run) => run.strategy === strategy)
          const dots = stackDots(own, valueOf, { min, max, bins: 40 })
          const highest = Math.max(...dots.map(({ level }) => Math.abs(level)))
          const spacing = Math.min(DOT_REM, MOST_REM / Math.max(1, highest))
          return (
            <li key={strategy}>
              <p className="flex justify-between gap-4 text-sm">
                <span className="font-medium">{strategy}</span>
                <span className="text-muted">
                  Average {mean(own.map(valueOf)).toFixed(1)}
                </span>
              </p>
              <div className="relative mx-2 mt-2"
                style={{ height: `${2 * highest * spacing + 2}rem` }}
             >
                <span className="absolute inset-x-0 top-1/2 h-px bg-line-strong" />
                {target !== undefined && (
                  <span
                    className="absolute inset-y-0 border-l-2 border-dashed border-ink/50"
                    style={{ left: left(target) }}
                  />
                )}
                {dots.map(({ item, at, level }) => (
                  <RunDot
                    key={item.id}
                    run={item}
                    simulationId={simulation.id}
                    fact={`${words(outcome)} ${valueOf(item)}`}
                    style={{ left: `${at * 100}%`, top: `calc(50% - ${level * spacing}rem)` }}
                  />
                ))}
              </div>
            </li>
          )
        })}
      </ul>
      <div className="relative mx-2 mt-1 h-5 text-xs text-muted" aria-hidden="true">
        {ticks.map((tick) => (
          <span key={tick} className="absolute -translate-x-1/2" style={{ left: left(tick) }}>
            {tick.toLocaleString('en-GB')}
          </span>
        ))}
      </div>
    </Card>
  )
}
