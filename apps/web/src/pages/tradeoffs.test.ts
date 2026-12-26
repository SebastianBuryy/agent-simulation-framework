import { describe, expect, it } from 'vitest'
import type { SimulationDetail } from '../api/generated/types.gen'
import { tradeoffs } from './tradeoffs'

const run = (strategy: string, result: string, success: boolean, compromise = false) => ({
  strategy,
  success,
  compromise,
  status: 'completed',
  outcome_values: { result },
})

function simulation(overrides: object = {}): SimulationDetail {
  return {
    scenario: {
      compromise: { statement: 'An assessment', rule: {} },
      outcomes: [
        { name: 'agreed', type: 'boolean' },
        { name: 'result', type: 'category', categories: ['stops_driving', 'assessment', 'refused'] },
      ],
    },
    runs: [
      run('Facts', 'stops_driving', true),
      run('Facts', 'assessment', false, true),
      run('Facts', 'refused', false),
      run('Facts', 'refused', false),
      run('Gentle', 'stops_driving', true),
      { ...run('Gentle', 'refused', false), success: null, status: 'failed' },
    ],
    report: {
      strategies: [
        { strategy: 'Gentle', successes: 1, runs_scored: 1, compromises: 0 },
        { strategy: 'Facts', successes: 1, runs_scored: 4, compromises: 1 },
        { strategy: 'Unplayed', successes: 0, runs_scored: 0, compromises: 0 },
      ],
      distinctions: [
        {
          strategy: 'Facts',
          outcome: 'result',
          value: 'refused',
          count: 11,
          runs: 30,
          other_count: 5,
          other_runs: 60,
        },
      ],
    },
    ...overrides,
  } as unknown as SimulationDetail
}

describe('what each approach gets you', () => {
  it('says what it got, what it risked and what sets it apart', () => {
    const [, facts] = tradeoffs(simulation())
    expect(facts).toMatchObject({
      strategy: 'Facts',
      gets: 'Goal met in 1 of 4',
      settles: '1 more ended in a compromise you would accept',
      risk: '2 of 4 got you neither. How they ended: refused (2).',
      apart: ['Result, refused: 11 of 30, against 5 of 60 with the other approaches.'],
    })
  })

  it('counts only conversations with a result, and leaves out approaches without any', () => {
    const rows = tradeoffs(simulation())
    expect(rows.map(({ strategy }) => strategy)).toEqual(['Gentle', 'Facts'])
    expect(rows[0]).toMatchObject({ settles: undefined, risk: 'None of these went wrong.', apart: [] })
  })

  it('says which result met the goal when more than one can', () => {
    const either = simulation()
    either.runs = either.runs.map((run) => ({ ...run, success: run.success || run.compromise }))
    expect(tradeoffs(either)[0]?.gets).toBe('Goal met in 1 of 1: stops driving (1)')
    expect(tradeoffs(either)[1]?.gets).toContain(': stops driving (1), assessment (1)')
  })

  it('speaks of the goal alone when there is no compromise to accept', () => {
    const plain = simulation()
    plain.scenario.compromise = null
    expect(tradeoffs(plain)[1]?.risk).toContain('missed the goal')
  })
})
