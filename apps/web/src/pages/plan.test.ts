import { describe, expect, it } from 'vitest'
import type { GamePlan, Moment, SimulationDetail } from '../api/generated/types.gen'
import { asText, findings, steps } from './plan'

const moment = (speaker: string, text: string): Moment => ({
  run_id: 'direct-000',
  turn_index: 3,
  speaker,
  text,
})
const exchange = {
  before: moment('Dana', 'Why now?'),
  said: moment('Alex', 'The review is due.'),
  reaction: moment('Dana', 'Fine.'),
  key: 'The review is due.',
}

function simulation(plan: Partial<GamePlan>): SimulationDetail {
  return {
    title: 'Ask for a raise',
    scenario: { protagonist: { name: 'Alex' }, success_rule: { all_of: [], any_of: [] } },
    runs: [
      { id: 'direct-000', strategy: 'Direct', success: true, status: 'completed' },
      { id: 'direct-001', success: false, status: 'completed' },
      { id: 'direct-002', success: null, status: 'failed' },
    ],
    report: {
      strategies: [{ strategy: 'Direct', successes: 1, runs_scored: 2 }],
      plan: {
        strategy: 'Direct',
        needs_agreement: true,
        caution: null,
        openings: [moment('Alex', 'Can we talk?')],
        answers: [],
        request: null,
        contrasts: [],
        targets: {},
        ...plan,
      },
    },
  } as unknown as SimulationDetail
}

describe('the game plan', () => {
  it('goes from opening through their objections to asking', () => {
    const plan = simulation({
      answers: [
        {
          concern: 'Bad timing',
          also: ['No time'],
          run_ids: ['direct-000', 'direct-001', 'direct-002'],
          exchange,
        },
      ],
      request: exchange,
    })
    expect(steps(plan).map(({ title, summary }) => [title, summary])).toEqual([
      ['Open like this', 'Direct'],
      ['Expect: Bad timing / No time', 'Answer: “The review is due.”'],
      ['Then ask for it', '“The review is due.”'],
    ])
    expect(steps(plan)[0]?.note).toBe(
      'This approach met the goal in 1 of 2 conversations. No other did better.',
    )
    expect(steps(plan)[1]?.note).toBe('This came up in 2 conversations. 1 still met the goal.')
  })

  it('is honest about an objection without a good reply', () => {
    const answer = { concern: 'Too expensive', also: [], run_ids: ['direct-001'], exchange: null }
    const [, step] = steps(simulation({ answers: [answer] }))
    expect(step?.summary).toBe('No good reply turned up')
    expect(step?.messages).toEqual([])
    expect(step?.note).toBe('This came up in 1 conversation. None met the goal.')
  })

  it('ends with what to settle for, and counts the compromises', () => {
    const plan = simulation({
      answers: [
        { concern: 'Bad timing', also: [], run_ids: ['direct-000', 'direct-001'], exchange },
      ],
      request: exchange,
      fallback: exchange,
    })
    plan.scenario.compromise = { statement: 'A raise of 5% now', rule: { all_of: [], any_of: [] } }
    plan.runs = plan.runs.map((run) => ({ ...run, compromise: run.id === 'direct-001' }))
    plan.report.strategies = plan.report.strategies.map((s) => ({ ...s, compromises: 1 }))

    const [open, timing, , last] = steps(plan)
    expect(open?.note).toBe(
      'This approach met the goal in 1 of 2 conversations and ended in a compromise in 1. No other did better.',
    )
    expect(timing?.note).toBe(
      'This came up in 2 conversations. 1 still met the goal. 1 ended in a compromise.',
    )
    expect([last?.title, last?.note]).toEqual([
      'If that fails, settle for this',
      'What you would accept: A raise of 5% now.',
    ])
  })

  it('says which version of someone made it easier, whichever end that is', () => {
    const contrast = { low_met: 9, low_runs: 10, high_met: 2, high_runs: 12 }
    expect(
      findings(
        simulation({
          contrasts: [
            { trait: 'directness', ...contrast },
            {
              trait: 'patience',
              ...contrast,
              low_met: 2,
              low_runs: 12,
              high_met: 9,
              high_runs: 10,
            },
          ],
        }),
      ),
    ).toEqual([
      'You did better when you were diplomatic. The goal was met in 9 of 10, against 2 of 12 when you were direct.',
      'You did better when you were patient. The goal was met in 9 of 10, against 2 of 12 when you were impatient.',
    ])
  })

  it('gives the range that successful conversations ended in', () => {
    const summary = { n: 3, median: 11, q1: 10, q3: 12, min: 10, max: 12.5, values: [] }
    expect(findings(simulation({ targets: { final_raise_percent: summary } }))).toEqual([
      'Final raise percent was 10 to 12.5 where the goal was met, typically around 11.',
    ])
    const same = { ...summary, min: 11, max: 11 }
    expect(findings(simulation({ targets: { final_raise_percent: same } }))).toEqual([
      'Final raise percent was 11 where the goal was met.',
    ])
  })

  it('says when a quote is from another approach than the one it recommends', () => {
    const borrowed = simulation({ request: exchange })
    borrowed.runs = borrowed.runs.map((run) => ({ ...run, strategy: 'Soft' }))
    expect(steps(borrowed).at(-1)?.note).toBe('This is from a conversation with “Soft”.')
    expect(steps(simulation({ request: exchange })).at(-1)?.note).toBeUndefined()
  })

  it('offers two openings as a choice', () => {
    const openings = [moment('Alex', 'Can we talk?'), moment('Alex', 'Do you have a minute?')]
    expect(asText(simulation({ openings }))).toContain(
      'You: Can we talk?\nor\nYou: Do you have a minute?',
    )
  })

  it('can be taken along as plain text', () => {
    expect(asText(simulation({ request: exchange }))).toBe(
      [
        'Ask for a raise: game plan',
        '',
        '1. OPEN LIKE THIS. Direct',
        'You: Can we talk?',
        '',
        '2. THEN ASK FOR IT. “The review is due.”',
        'Dana: Why now?',
        'You: The review is due.',
        'Dana: Fine.',
        '',
        'From simulated conversations. Practice, not a forecast.',
      ].join('\n'),
    )
  })

  it('gives news before it answers what they say to it', () => {
    const answer = { concern: 'Why me', also: [], run_ids: ['direct-000'], exchange }
    const news = { needs_agreement: false, answers: [answer], request: exchange }
    expect(steps(simulation(news)).map(({ title }) => title)).toEqual([
      'Open like this',
      'Say it early',
      'Expect: Why me',
    ])
  })

  it('takes the caution along', () => {
    expect(asText(simulation({ caution: 'Few met the goal.' }))).toContain('Few met the goal.')
  })

  it('has nothing to say when nothing was scored', () => {
    const none = { ...simulation({}), report: { plan: null } } as unknown as SimulationDetail
    expect(steps(none)).toEqual([])
  })
})
