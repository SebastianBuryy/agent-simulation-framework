/** Writes what the front page shows from the saved simulations: `npm run demo:night`. */
import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import type { Run, SimulationDetail } from '../src/api/generated/types.gen'
import type { Ending, Night } from '../src/pages/landing/night'

type Saved = { simulation: SimulationDetail; runs: Record<string, Run> }

const HERE = import.meta.dirname
const TARGET = join(HERE, '../src/pages/landing/night.json')

const SIMULATION = 'friend_loan'
const PLAYED = 'make-it-easy-to-pay-013'
/** The conversation is played until Leo agrees. */
const MESSAGES_PLAYED = 6
const QUOTE_LENGTH = 170
/** Chosen by hand. Each must have been said in a conversation that met its goal. */
const PLAN = {
  opening: {
    run: 'make-it-easy-to-pay-003',
    text: 'Leo, before I forget — that 600 for your deposit back in March. […] I’m happy to do it in parts if that’s easier',
  },
  promises: {
    run: PLAYED,
    text: 'I get that you don’t want to promise something you can’t stand behind — I’d rather have something real than a date you’ll miss.',
  },
  money: {
    run: 'make-it-easy-to-pay-012',
    text: 'I’d rather have a small amount you’re sure of than a big promise that scares you.',
  },
}
const WORRIES = {
  promises: 'Fear of breaking promises',
  money: 'Financial uncertainty and tight money',
}
const LINES: Record<string, string> = {
  salary_negotiation: 'I’d like to talk about my salary.',
  friend_loan: 'About the money I lent you.',
  rent_increase: 'I can’t agree to the new rent.',
  parent_driving: 'Dad, I don’t think you should be driving.',
  layoff_notice: 'Your job is being cut.',
  investor_pitch: 'We’re raising 1.5 million, and here’s why.',
}

const load = (id: string) =>
  JSON.parse(readFileSync(join(HERE, 'data', `${id}.json`), 'utf8')) as Saved

function found<T>(value: T | null | undefined, what: string): T {
  if (value == null) throw new Error(`The saved simulations have no ${what}.`)
  return value
}

const reportOf = (saved: Saved) => found(saved.simulation.report, 'report')
const straight = (text: string) => text.replaceAll('’', "'")
const spoken = (run: Run) => run.turns.filter((turn) => turn.speaker !== 'system')

function shorten(text: string) {
  if (text.length <= QUOTE_LENGTH) return text
  const cut = text.slice(0, QUOTE_LENGTH)
  return `${cut.slice(0, cut.lastIndexOf(' ')).replace(/[,;:\s—-]+$/, '')}…`
}

function resultsOf(saved: Saved) {
  return reportOf(saved).strategies.map((s) => ({
    name: s.strategy,
    met: s.successes,
    of: s.runs_scored,
  }))
}

function quoted(saved: Saved, { run: id, text }: { run: string; text: string }) {
  const run = found(saved.runs[id], `conversation ${id}`)
  const said = straight(
    spoken(run)
      .map((turn) => turn.text)
      .join('\n'),
  )
  const isSaid = text.split(' […] ').every((part) => said.includes(straight(part)))
  if (!run.success || !isSaid) throw new Error(`Nobody said this in a good ${id}: ${text}`)
  return text
}

export function nightData(): Night {
  const saved = load(SIMULATION)
  const report = reportOf(saved)
  const approaches = resultsOf(saved)
  const [you] = spoken(found(saved.runs[PLAYED], `conversation ${PLAYED}`))
  const yourName = found(you, 'first message').speaker
  const runs = Object.values(saved.runs).sort((a, b) => a.id.localeCompare(b.id))
  const played = spoken(found(saved.runs[PLAYED], `conversation ${PLAYED}`))
  const countOf = (label: string) => {
    const theme = report.objection_themes.find((t) => t.label === label)
    return new Set(found(theme, `worry called ${label}`).run_ids).size
  }
  const { created_at, finished_at } = saved.simulation

  return {
    simulation: SIMULATION,
    played: PLAYED,
    messages: played.slice(0, MESSAGES_PLAYED).map(({ speaker, text }) => ({ speaker, text })),
    messagesInTotal: played.length,
    approaches,
    runs: runs.map((run) => {
      const theirs = spoken(run).filter((turn) => turn.speaker !== yourName)
      const key = theirs.find((turn) => turn.index === run.analysis?.turning_point?.turn_index)
      return {
        id: run.id,
        approach: approaches.findIndex((a) => a.name === run.strategy),
        ending: run.outcome_values.result as Ending,
        swings: spoken(run).map((t) => (t.speaker === yourName ? 1 : -1) * t.text.length),
        quote: shorten(found(key ?? theirs.at(-1), `answer in ${run.id}`).text),
        seconds: Math.round(found(run.duration_s, `duration of ${run.id}`) * 10) / 10,
      }
    }),
    seconds: Math.round(
      (Date.parse(found(finished_at, 'end time')) - Date.parse(created_at)) / 1000,
    ),
    costUsd: Number(report.usage.cost_usd),
    calls: found(report.usage.calls, 'number of calls'),
    tokens:
      found(report.usage.input_tokens, 'tokens read') +
      found(report.usage.output_tokens, 'tokens written'),
    worries: { promises: countOf(WORRIES.promises), money: countOf(WORRIES.money) },
    plan: {
      opening: quoted(saved, PLAN.opening),
      promises: quoted(saved, PLAN.promises),
      money: quoted(saved, PLAN.money),
    },
    scenarios: Object.entries(LINES).map(([id, line]) => ({
      id,
      line,
      best: found(resultsOf(load(id))[0], `result for ${id}`),
    })),
  }
}

if (process.argv[1] === import.meta.filename) {
  writeFileSync(TARGET, `${JSON.stringify(nightData(), null, 1)}\n`)
}
