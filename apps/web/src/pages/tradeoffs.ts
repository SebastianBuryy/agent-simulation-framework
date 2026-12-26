import type { RunSummary, SimulationDetail } from '../api/generated/types.gen'
import { isScored } from '../lib/chart'
import { words } from '../lib/format'

/** What an approach got, what it risked, and what it led to more often than the others. */
export type Tradeoff = {
  strategy: string
  gets: string
  settles: string | undefined
  risk: string
  apart: string[]
}

/** One entry for each approach with results, the best first. */
export function tradeoffs({ report, runs, scenario }: SimulationDetail): Tradeoff[] {
  // The first list of results is the main one. The others describe it further.
  const ending = scenario.outcomes.find(({ type }) => type === 'category')
  const endings = (of: RunSummary[]) =>
    (ending?.categories ?? [])
      .map((value) => ({
        value,
        count: of.filter((run) => run.outcome_values[ending?.name ?? ''] === value).length,
      }))
      .filter(({ count }) => count > 0)
      .toSorted((a, b) => b.count - a.count)
  const listed = (of: RunSummary[]) =>
    endings(of)
      .map(({ value, count }) => `${words(value).toLowerCase()} (${count})`)
      .join(', ')
  const scoredRuns = runs.filter(isScored)
  // Only worth saying when the goal can be met in more than one way.
  const isVaried = endings(scoredRuns.filter((run) => run.success)).length > 1
  return report.strategies
    .filter(({ runs_scored: scored }) => scored > 0)
    .map(({ strategy, successes, runs_scored: scored, compromises = 0 }) => {
      const own = scoredRuns.filter((run) => run.strategy === strategy)
      const missed = own.filter((run) => !run.success && !run.compromise)
      const met = listed(own.filter((run) => run.success))
      const lost = listed(missed)
      const how = lost ? ` How they ended: ${lost}.` : ''
      const verdict = scenario.compromise ? 'got you neither' : 'missed the goal'
      return {
        strategy,
        gets: `Goal met in ${successes} of ${scored}${isVaried && met ? `: ${met}` : ''}`,
        settles: compromises
          ? `${compromises} more ended in a compromise you would accept`
          : undefined,
        risk:
          missed.length === 0
            ? 'None of these went wrong.'
            : `${missed.length} of ${scored} ${verdict}.${how}`,
        apart: report.distinctions
          .filter((distinction) => distinction.strategy === strategy)
          .map(
            ({ outcome, value, count, runs: tries, other_count: others, other_runs: rest }) =>
              `${words(outcome)}, ${words(value).toLowerCase()}: ${count} of ${tries}, against ${others} of ${rest} with the other approaches.`,
          ),
      }
    })
}
