import { describe, expect, it } from 'vitest'
import type { SimulationDetail } from '../api/generated/types.gen'
import { expectation, tradeoffs } from './tradeoffs'

const run = (strategy: string, result: string, success: boolean, compromise = false) => ({
  strategy,
  success,
  compromise,
  status: 'completed',
  outcome_values: { result },
})
const apart = { strategy: 'Facts', count: 10, runs: 30, other_count: 3, other_runs: 60 }

function simulation(): SimulationDetail {
  return {
    scenario: {
      compromise: { statement: 'An assessment', rule: {} },
      outcomes: [
        { name: 'agreed', type: 'boolean' },
        {
          name: 'result',
          type: 'category',
          categories: ['stops_driving', 'assessment', 'refused'],
        },
        { name: 'closeness', type: 'category', categories: ['closer', 'unchanged'] },
      ],
    },
    runs: [
      run('Gentle', 'stops_driving', true),
      { ...run('Gentle', 'refused', false), success: null, status: 'failed' },
      run('Facts', 'stops_driving', true),
      run('Facts', 'assessment', false, true),
      run('Facts', 'refused', false),
      run('Facts', 'refused', false),
    ],
    report: {
      strategies: [
        { strategy: 'Gentle', successes: 1, runs_scored: 1, compromises: 0 },
        { strategy: 'Facts', successes: 1, runs_scored: 4, compromises: 1 },
        { strategy: 'Unplayed', successes: 0, runs_scored: 0, compromises: 0 },
      ],
      distinctions: [
        { ...apart, outcome: 'result', value: 'refused', other_count: 0 },
        { ...apart, outcome: 'closeness', value: 'unchanged' },
      ],
    },
  } as unknown as SimulationDetail
}

/** The same conversations, when an assessment counts as the goal too. */
function either(): SimulationDetail {
  const lenient = simulation()
  lenient.scenario.compromise = null
  lenient.runs = lenient.runs.map((each) => ({
    ...each,
    success: each.success ?? null,
    ...(each.compromise ? { success: true, compromise: false } : {}),
  }))
  return lenient
}

describe('what each approach gets you', () => {
  it('shows how its conversations ended, in the order of the scenario', () => {
    const [, facts] = tradeoffs(simulation())
    expect(facts).toMatchObject({
      strategy: 'Facts',
      met: '1 of 4 met the goal',
      rest: '1 more ended in a compromise you would accept. 2 got neither.',
    })
    expect(facts?.parts.map(({ label, count }) => [label, count])).toEqual([
      ['Stops driving', 1],
      ['Assessment', 1],
      ['Refused', 2],
    ])
  })

  it('says in plain words what sets it apart', () => {
    const [gentle, facts] = tradeoffs(simulation())
    expect(gentle?.apart).toEqual([])
    expect(facts?.apart).toEqual([
      '“Refused” came up in 10 of 30, against none of 60 with the others.',
      'Closeness was “unchanged” in 10 of 30, against 3 of 60 with the others.',
    ])
  })

  it('counts only conversations with a result, and leaves out approaches without any', () => {
    const rows = tradeoffs(simulation())
    expect(rows.map(({ strategy }) => strategy)).toEqual(['Gentle', 'Facts'])
    expect(rows[0]?.parts).toHaveLength(1)
    expect(rows[0]?.rest).toBeUndefined()
  })

  it('falls back on the goal when the scenario has no list of results', () => {
    const plain = simulation()
    plain.scenario.outcomes = plain.scenario.outcomes.slice(0, 1)
    expect(tradeoffs(plain)[1]?.parts.map(({ label, count }) => [label, count])).toEqual([
      ['Goal met', 1],
      ['Compromise', 1],
      ['Neither', 2],
    ])
  })
})

describe('what to expect of the best approach', () => {
  it('is only said when the goal can be met in more than one way', () => {
    expect(expectation(simulation())).toBeUndefined()
    expect(expectation(either())).toBe(
      'Expect “stops driving”: the one that met the goal ended that way, and none in “assessment”.',
    )
  })

  it('counts each way when the best approach had several', () => {
    const mixed = either()
    mixed.report.strategies = mixed.report.strategies.slice(1)
    expect(expectation(mixed)).toBe(
      'Of the 2 that met the goal, 1 ended in “stops driving” and 1 in “assessment”.',
    )
  })
})
