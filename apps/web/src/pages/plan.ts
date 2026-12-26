import type { Contrast, Exchange, Moment, SimulationDetail } from '../api/generated/types.gen'
import { isScored } from '../lib/chart'
import { words } from '../lib/format'
import { TRAITS } from '../lib/traits'

export const ORIGIN = 'From simulated conversations. Practice, not a forecast.'

/** One thing to be ready for, with the messages that show how it went. */
export type Step = {
  title: string
  summary: string
  messages: Moment[]
  /** Whether the messages are different ways to say it, rather than an exchange. */
  isChoice?: boolean
  note?: string | undefined
}

const told = ({ before, said, reaction, key }: Exchange) => ({
  summary: `“${key}”`,
  messages: [before, said, reaction],
})

/** The game plan in the order of the real conversation. */
export function steps(simulation: SimulationDetail): Step[] {
  const { plan, strategies } = simulation.report
  if (!plan) return []
  const { strategy, openings, answers, request, fallback, needs_agreement: isAsking } = plan
  const approachOf = new Map(simulation.runs.map((run) => [run.id, run.strategy]))
  /** A plan holds together best when it follows one approach, so an exception is pointed out. */
  const borrowed = ({ said }: Exchange) => {
    const from = approachOf.get(said.run_id)
    return from && strategy && from !== strategy
      ? `This is from a conversation with “${from}”.`
      : undefined
  }
  const key = request
    ? [
        {
          title: isAsking ? 'Then ask for it' : 'Say it early',
          ...told(request),
          note: borrowed(request),
        },
      ]
    : []
  const least = simulation.scenario.compromise?.statement.replace(/\.$/, '')
  const settle = fallback
    ? [
        {
          title: 'If that fails, settle for this',
          ...told(fallback),
          note: joined(least && `What you would accept: ${least}.`, borrowed(fallback)),
        },
      ]
    : []
  const settled = new Set(simulation.runs.filter((run) => run.compromise).map(({ id }) => id))
  const met = new Map(simulation.runs.filter(isScored).map((run) => [run.id, run.success]))
  const best = strategies.find((report) => report.strategy === strategy)
  return [
    ...(best && openings.length > 0
      ? [
          {
            title: 'Open like this',
            summary: best.strategy,
            messages: openings,
            isChoice: true,
            note: `This approach met the goal in ${best.successes} of ${best.runs_scored} conversations${best.compromises ? ` and ended in a compromise in ${best.compromises}` : ''}. No other did better.`,
          },
        ]
      : []),
    // News comes first and an answer to it later. A request comes when the doubts are dealt with.
    ...(isAsking ? [] : key),
    ...answers.map(({ concern, also, run_ids: ids, exchange }) => {
      const raised = ids.filter((id) => met.has(id))
      const won = raised.filter((id) => met.get(id)).length
      const lesser = raised.filter((id) => settled.has(id)).length
      return {
        title: `Expect: ${[concern, ...also].join(' / ')}`,
        ...(exchange
          ? { ...told(exchange), summary: `Answer: “${exchange.key}”` }
          : { summary: 'No good reply turned up', messages: [] }),
        note: joined(
          `This came up in ${raised.length} ${raised.length === 1 ? 'conversation' : 'conversations'}. ${won === 0 ? 'None' : `${won} still`} met the goal.${lesser ? ` ${lesser} ended in a compromise.` : ''}`,
          exchange && borrowed(exchange),
        ),
      }
    }),
    ...(isAsking ? key : []),
    ...settle,
  ]
}

/** What clearly made a difference, and the numbers that successful conversations reached. */
export function findings(simulation: SimulationDetail): string[] {
  const { plan } = simulation.report
  if (!plan) return []
  return [
    ...plan.contrasts.map(difference),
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
  const blocks = steps(simulation).map(({ title, summary, messages, isChoice }, index) =>
    [
      `${index + 1}. ${title.toUpperCase()}. ${summary}`,
      messages
        .map(({ speaker, text }) => `${speakerName(speaker, simulation)}: ${text}`)
        .join(isChoice ? '\nor\n' : '\n'),
    ].join('\n'),
  )
  const found = findings(simulation).join('\n')
  const caution = simulation.report.plan?.caution
  return [
    `${simulation.title}: game plan`,
    ...(caution ? [caution] : []),
    ...blocks,
    ...(found ? [found] : []),
    ORIGIN,
  ].join('\n\n')
}

function difference({ trait, ...counts }: Contrast): string {
  const levels = TRAITS.find(({ name }) => name === trait)?.words
  const low = { word: levels?.[1], met: counts.low_met, runs: counts.low_runs }
  const high = {
    word: levels?.[3],
    met: counts.high_met,
    runs: counts.high_runs,
  }
  const [better, worse] = low.met / low.runs > high.met / high.runs ? [low, high] : [high, low]
  return `You did better when you were ${better.word}. The goal was met in ${better.met} of ${better.runs}, against ${worse.met} of ${worse.runs} when you were ${worse.word}.`
}

const joined = (...sentences: (string | null | undefined)[]) =>
  sentences.filter(Boolean).join(' ') || undefined

const number = (value: number) => String(Math.round(value * 10) / 10)
