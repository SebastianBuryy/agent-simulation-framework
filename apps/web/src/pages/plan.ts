import type { Contrast, Moment, SimulationDetail } from '../api/generated/types.gen'
import { isScored } from '../lib/chart'
import { words } from '../lib/format'
import { TRAITS } from '../lib/traits'

export const ORIGIN = 'From simulated conversations. Practice, not a forecast.'

/** One thing to be ready for, with the messages that show how it went. */
export type Step = { title: string; tip: string; messages: Moment[]; note?: string }

/** The game plan in the order of the real conversation. */
export function steps(simulation: SimulationDetail): Step[] {
  const { plan, strategies } = simulation.report
  if (!plan) return []
  const { strategy, openings, answers, request } = plan
  const met = new Map(simulation.runs.filter(isScored).map((run) => [run.id, run.success]))
  const best = strategies.find((report) => report.strategy === strategy)
  return [
    ...(best && openings.length > 0
      ? [
          {
            title: 'Open',
            tip: best.strategy,
            messages: openings,
            note: `This approach met the goal in ${best.successes} of ${best.runs_scored} conversations. No other did better.`,
          },
        ]
      : []),
    ...answers.map(({ concern, run_ids: ids, exchange, tip }) => {
      const raised = ids.filter((id) => met.has(id))
      const won = raised.filter((id) => met.get(id)).length
      return {
        title: concern,
        tip: tip ?? 'No good reply turned up',
        messages: exchange ? [exchange.before, exchange.said, exchange.reaction] : [],
        note: `This came up in ${raised.length} ${raised.length === 1 ? 'conversation' : 'conversations'}. ${won === 0 ? 'None' : `${won} still`} met the goal.`,
      }
    }),
    ...(request
      ? [
          {
            title: 'Ask for it',
            tip: request.tip,
            messages: [request.exchange.before, request.exchange.said, request.exchange.reaction],
          },
        ]
      : []),
  ]
}

/** What clearly made a difference, and the numbers that successful conversations reached. */
export function findings(simulation: SimulationDetail): string[] {
  const { plan } = simulation.report
  if (!plan) return []
  const you = simulation.scenario.protagonist.name
  return [
    ...plan.contrasts.map((contrast) => difference(contrast, contrast.person === you)),
    ...Object.entries(plan.targets).map(([name, { min, median, max }]) =>
      min === max
        ? `${words(name)} was ${number(min)} where the goal was met.`
        : `${words(name)} was ${number(min)} to ${number(max)} where the goal was met, typically around ${number(median)}.`,
    ),
  ]
}

export const speakerName = (speaker: string, { scenario }: SimulationDetail) =>
  speaker === scenario.protagonist.name ? 'You' : speaker

/** The whole plan as text, to paste into notes or a message. */
export function asText(simulation: SimulationDetail): string {
  const blocks = steps(simulation).map(({ title, tip, messages }) =>
    [
      `${title.toUpperCase()}: ${tip}`,
      ...messages.map(({ speaker, text }) => `${speakerName(speaker, simulation)}: ${text}`),
    ].join('\n'),
  )
  const found = findings(simulation).join('\n')
  return [
    `${simulation.title}: game plan`,
    ...blocks,
    ...(found ? [found] : []),
    ORIGIN,
  ].join('\n\n')
}

function difference({ person, trait, ...counts }: Contrast, isYou: boolean): string {
  const levels = TRAITS.find(({ name }) => name === trait)?.words
  const low = { word: levels?.[1], met: counts.low_met, runs: counts.low_runs }
  const high = { word: levels?.[3], met: counts.high_met, runs: counts.high_runs }
  const [better, worse] =
    low.met / low.runs > high.met / high.runs ? [low, high] : [high, low]
  const who = isYou ? 'you were' : `${person} was`
  const start = isYou ? 'You did better' : 'It went better'
  return `${start} when ${who} ${better.word}. The goal was met in ${better.met} of ${better.runs}, against ${worse.met} of ${worse.runs} when ${who} ${worse.word}.`
}

const number = (value: number) => String(Math.round(value * 10) / 10)
