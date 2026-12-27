import type {
  RunSummary,
  SimulationDetail,
  SimulationSummary,
  TurningLine,
} from '../api/generated/types.gen'
import { modelName } from '../lib/format'

export function headline(simulation: SimulationDetail): string {
  const { status, successes, runs_finished: finished, runs_scored: scored } = simulation
  if (status === 'failed' && finished === 0) return 'This broke off'
  if (finished === 0) return 'Stopped before any conversation ended'
  if (scored === 0) return 'No conversation got a result'
  if (successes === 0 && simulation.compromises) {
    return `Never the full goal, but ${compromises(simulation.compromises)} in ${scored}`
  }
  if (successes === 0) return `It didn’t work in any of ${scored}`
  const best = winner(simulation)
  if (best) return `${best.strategy}: ${best.successes} of ${best.runs_scored}`
  if (successes === scored) return 'It worked every time'
  return successes === 1
    ? `It worked once in ${scored}`
    : `It worked ${successes} times in ${scored}`
}

/** The approach that met the goal most often, if there was a choice and no tie. */
function winner({ report }: SimulationDetail) {
  const [best, second] = report.strategies.filter(({ runs_scored: scored }) => scored > 0)
  if (!best || !second) return undefined
  const isTied = best.successes * second.runs_scored === second.successes * best.runs_scored
  return isTied ? undefined : best
}

export function caveat(simulation: SimulationDetail): string {
  const {
    status,
    model,
    runs_finished: finished,
    runs_scored: scored,
    runs_total: total,
    error,
  } = simulation
  const early = {
    running: '',
    finished: '',
    cancelled: `You stopped this after ${finished} of ${total} conversations. `,
    interrupted: `The app closed after ${finished} of ${total} conversations. `,
    failed: `This broke off after ${finished} of ${total} conversations. ${sentence(error)}`,
  }[status]
  const lost = finished - scored
  const unscored =
    lost > 0 && scored > 0
      ? `${lost} ${lost === 1 ? 'conversation got no result and is' : 'conversations got no result and are'} not counted. `
      : ''
  const broken = scored === 0 && !error ? simulation.runs.find((run) => run.error)?.error : null
  const reason = broken ? `The first one broke off. ${sentence(broken)}` : ''
  return `${early}${unscored}${reason}In simulation, on ${modelName(model)}. These people are made up, so treat this as practice, not a forecast.`
}

/** What the draft made up about the others, which the result depends on. */
export function guessed({ scenario }: SimulationDetail): string {
  const isGuess = (text?: string) => !!text && scenario.guesses.includes(text)
  const unsaid = scenario.counterparts.flatMap(({ name, reason, worry }) => [
    ...(isGuess(reason) ? [`what ${name} has against it`] : []),
    ...(isGuess(worry) ? [`what worries ${name}`] : []),
  ])
  if (unsaid.length === 0) return ''
  return `You did not say ${unsaid.join(' or ')}, so the draft guessed. If the guess is wrong, this result may be too.`
}

/** Ends an error message like a sentence, whether or not it already does. */
function sentence(text: string | null): string {
  return text ? `${text.replace(/[.\s]+$/, '')}. ` : ''
}

const compromises = (count: number) => `${count} compromise${count === 1 ? '' : 's'}`

/** How a simulation went, in a few words for the list of past ones. */
export function tally(simulation: SimulationSummary): string {
  const { status, successes, runs_finished: finished, runs_scored: scored } = simulation
  if (status === 'running') return `${finished} of ${simulation.runs_total} done`
  if (finished === 0) return 'None finished'
  if (scored === 0) return 'No results'
  const met = `${successes} of ${scored} met`
  if (!simulation.compromises) return met
  return `${met}, ${compromises(simulation.compromises)}`
}

const MOST_TRIES = 100
/** Fewer tries than this rarely tell two approaches apart. */
const WORTHWHILE_TRIES = 25

/** The tries per approach an ended simulation can go up to, or nothing when it is full. */
export function addition(simulation: SimulationDetail) {
  const { runs_per_strategy: tries, runs, runs_total: total } = simulation
  const played = runs.filter(({ status }) => status !== 'failed' && status !== 'aborted').length
  if (played < total) return { least: tries, suggested: tries }
  if (tries >= MOST_TRIES) return undefined
  const suggested = Math.min(MOST_TRIES, Math.max(WORTHWHILE_TRIES, tries * 2))
  return { least: tries + 1, suggested }
}

type Decided = RunSummary & { turning_line: TurningLine }

/** The conversations that missed the goal, one for each reason. */
export function setbacks(runs: RunSummary[]): Decided[] {
  const missed = runs.filter(
    (run): run is Decided => run.success === false && run.turning_line !== null,
  )
  return [
    ...new Map(missed.toReversed().map((run) => [run.turning_line.reason, run])).values(),
  ].toReversed()
}

/** How many missed goals may only have needed more time, if any did. */
export function cutOff({ runs, scenario }: SimulationDetail): string | undefined {
  const missed = runs.filter(({ success }) => success === false)
  const cut = missed.filter((run) => run.ended_naturally === false).length
  if (cut === 0) return undefined
  const all = missed.length === 1 ? 'The one' : cut === 2 ? 'Both' : `All ${cut}`
  const who = cut === missed.length ? all : `${cut} of the ${missed.length}`
  return `${who} that missed the goal reached the limit of ${scenario.limits.max_turns} messages before the conversation came to an end.`
}
