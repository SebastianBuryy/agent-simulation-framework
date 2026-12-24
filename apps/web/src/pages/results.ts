import type { SimulationDetail, SimulationSummary } from '../api/generated/types.gen'
import { modelName } from '../lib/format'

export function headline(simulation: SimulationDetail): string {
  const { status, successes, runs_finished: finished, runs_scored: scored } = simulation
  if (status === 'failed' && finished === 0) return 'This broke off'
  if (finished === 0) return 'Stopped before any conversation ended'
  if (scored === 0) return 'No conversation got a result'
  if (successes === 0) return `It didn’t work in any of ${scored}`
  if (successes === scored) return 'It worked every time'
  return successes === 1 ? `It worked once in ${scored}` : `It worked ${successes} times in ${scored}`
}

export function caveat(simulation: SimulationDetail): string {
  const { status, model, runs_finished: finished, runs_scored: scored, runs_total: total, error } =
    simulation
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

/** Ends an error message like a sentence, whether or not it already does. */
function sentence(text: string | null): string {
  return text ? `${text.replace(/[.\s]+$/, '')}. ` : ''
}

/** How a simulation went, in a few words for the list of past ones. */
export function tally(simulation: SimulationSummary): string {
  const { status, successes, runs_finished: finished, runs_scored: scored } = simulation
  if (status === 'running') return `${finished} of ${simulation.runs_total} done`
  if (finished === 0) return 'None finished'
  return scored === 0 ? 'No results' : `${successes} of ${scored} met`
}
