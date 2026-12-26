import type { Distinction, RunSummary, SimulationDetail } from '../api/generated/types.gen'
import { isScored } from '../lib/chart'
import { words } from '../lib/format'

/** By the result's place in the scenario, so that it looks the same for every approach. */
const FILLS = [
  'bg-ink',
  'bg-accent',
  'bg-unmet',
  'bg-tint border-2 border-accent',
  'border-2 border-ink',
]

/** One kind of ending, and how many conversations came to it. */
export type Part = { label: string; count: number; fill: string }

export type Tradeoff = {
  strategy: string
  met: string
  /** What became of the others, when there is a compromise they could have ended in. */
  rest: string | undefined
  parts: Part[]
  /** What it led to clearly more often than the other approaches. */
  apart: string[]
}

/** One entry for each approach with results, the best first. */
export function tradeoffs(simulation: SimulationDetail): Tradeoff[] {
  const { report, scenario } = simulation
  const main = mainOutcome(simulation)
  return report.strategies
    .filter(({ runs_scored: scored }) => scored > 0)
    .map(({ strategy, successes, runs_scored: scored }) => {
      const own = simulation.runs.filter((run) => run.strategy === strategy && isScored(run))
      return {
        strategy,
        met: `${successes} of ${scored} met the goal`,
        rest: scenario.compromise ? remainder(own) : undefined,
        parts: main
          ? parts(main.categories ?? [], (value) => count(own, main.name, value))
          : byGoal(own),
        apart: report.distinctions
          .filter((distinction) => distinction.strategy === strategy)
          .map((distinction) => inWords(distinction, distinction.outcome === main?.name)),
      }
    })
}

/** The kinds of ending that came up, each with a look of its own. */
export function parts(categories: string[], countOf: (value: string) => number): Part[] {
  return categories
    .map((value, index) => ({
      label: words(value),
      count: countOf(value),
      fill: FILLS[index % FILLS.length] ?? '',
    }))
    .filter((part) => part.count > 0)
}

/** What meeting the goal meant with the best approach, if it can mean more than one thing. */
export function expectation(simulation: SimulationDetail): string | undefined {
  const main = mainOutcome(simulation)
  const best = simulation.report.strategies[0]
  if (!main || !best) return undefined
  const won = simulation.runs.filter((run) => isScored(run) && run.success)
  const ways = (main.categories ?? []).filter((value) => count(won, main.name, value) > 0)
  if (ways.length < 2) return undefined
  const own = won.filter((run) => run.strategy === best.strategy)
  const seen = ways
    .map((value) => ({ name: quoted(value), times: count(own, main.name, value) }))
    .filter(({ times }) => times > 0)
    .toSorted((a, b) => b.times - a.times)
  const [first, ...others] = seen
  if (!first) return undefined
  if (others.length === 0) {
    const missing = ways.map(quoted).filter((name) => name !== first.name)
    const all = own.length === 1 ? 'the one' : `all ${own.length}`
    return `Expect ${first.name}: ${all} that met the goal ended that way, and none in ${listed(missing, 'or')}.`
  }
  const each = seen.map(({ name, times }, index) =>
    index === 0 ? `${times} ended in ${name}` : `${times} in ${name}`,
  )
  return `Of the ${own.length} that met the goal, ${listed(each, 'and')}.`
}

/** The first list of results is the main one. The others describe it further. */
export const mainOutcome = ({ scenario }: SimulationDetail) =>
  scenario.outcomes.find(({ type }) => type === 'category')

const count = (runs: RunSummary[], outcome: string, value: string) =>
  runs.filter((run) => run.outcome_values[outcome] === value).length

const quoted = (value: string) => `“${words(value).toLowerCase()}”`

function listed(names: string[], word: 'and' | 'or'): string {
  const last = names.at(-1) ?? ''
  return names.length > 1 ? `${names.slice(0, -1).join(', ')} ${word} ${last}` : last
}

function remainder(runs: RunSummary[]): string | undefined {
  const settled = runs.filter((run) => run.compromise).length
  const neither = runs.filter((run) => !run.success && !run.compromise).length
  const sentences = [
    ...(settled ? [`${settled} more ended in a compromise you would accept.`] : []),
    ...(neither ? [`${neither} got neither.`] : []),
  ]
  return sentences.join(' ') || undefined
}

/** For a scenario without a list of results. */
function byGoal(runs: RunSummary[]): Part[] {
  const met = runs.filter((run) => run.success).length
  const settled = runs.filter((run) => run.compromise).length
  return [
    { label: 'Goal met', count: met, fill: 'bg-ink' },
    { label: 'Compromise', count: settled, fill: 'border-2 border-ink' },
    {
      label: settled ? 'Neither' : 'Goal missed',
      count: runs.length - met - settled,
      fill: 'bg-unmet',
    },
  ].filter((part) => part.count > 0)
}

function inWords(distinction: Distinction, isMain: boolean): string {
  const { outcome, value, count: times, runs, other_count: others, other_runs: rest } = distinction
  const what = isMain ? `“${words(value)}” came up` : `${words(outcome)} was ${quoted(value)}`
  return `${what} in ${times} of ${runs}, against ${others || 'none'} of ${rest} with the others.`
}
