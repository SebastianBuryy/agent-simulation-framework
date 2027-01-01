import { describe, expect, it } from 'vitest'
import type { RunSummary, SimulationDetail } from '../api/generated/types.gen'
import { addition, caveat, cutOff, guessed, headline, setbacks, tally } from './results'

const simulation = (part: Partial<SimulationDetail>) =>
  ({
    status: 'finished',
    model: 'fake',
    runs_total: 100,
    runs_finished: 100,
    runs_scored: 100,
    successes: 0,
    error: null,
    runs: [],
    report: { strategies: [] },
    ...part,
  }) as SimulationDetail

describe('results', () => {
  it('counts only the conversations with a result', () => {
    const some = simulation({ runs_scored: 40, successes: 10 })
    expect(headline(some)).toBe('It worked 10 times in 40')
    expect(tally(some)).toBe('10 of 40 met')
    const close = simulation({ runs_scored: 40, successes: 0, compromises: 12 })
    expect(headline(close)).toBe('Never the full goal, but 12 compromises in 40')
    expect(tally({ ...some, compromises: 1 })).toBe('10 of 40 met, 1 compromise')
    expect(tally({ ...some, compromises: 5 })).toBe('10 of 40 met, 5 compromises')
    expect(caveat(some)).toContain('60 conversations got no result and are not counted.')
    expect(headline(simulation({ runs_scored: 40, successes: 40 }))).toBe('It worked every time')
  })

  it('opens with the approach that did best, unless there is none', () => {
    const compared = (...rates: [string, number, number][]) =>
      simulation({
        successes: 47,
        runs_scored: 60,
        report: {
          strategies: rates.map(([strategy, successes, runs_scored]) => ({
            strategy,
            successes,
            runs_scored,
          })),
        } as SimulationDetail['report'],
      })
    expect(headline(compared(['Transport', 28, 30], ['Facts', 19, 30]))).toBe('Transport: 28 of 30')
    expect(headline(compared(['Transport', 14, 15], ['Facts', 28, 30]))).toBe(
      'It worked 47 times in 60',
    )
    expect(headline(compared(['Transport', 28, 30], ['Facts', 0, 0]))).toBe(
      'It worked 47 times in 60',
    )
  })

  it('does not call it a failure of yours when nothing got a result', () => {
    const none = simulation({ runs_scored: 0 })
    expect(headline(none)).toBe('No conversation got a result')
    expect(tally(none)).toBe('No results')
  })

  it('says why it gave up in whole sentences', () => {
    const reason = 'Stopped early, because no reply came for 34 seconds. Cannot reach ollama.'
    for (const error of [reason, reason.slice(0, -1)]) {
      const text = caveat(simulation({ status: 'failed', runs_finished: 3, runs_scored: 3, error }))
      expect(text).toMatch(
        /^This broke off after 3 of 100 conversations\. Stopped early, .* Cannot reach ollama\. Simulated on/,
      )
    }
  })

  it('says which parts of the people were guesses', () => {
    const counterparts = [
      { name: 'Priya', reason: 'New joiners need help.', worry: 'Losing the team.' },
      { name: 'Tom', reason: '', worry: '' },
    ]
    const drafted = (...guesses: string[]) =>
      simulation({ scenario: { counterparts, guesses } as unknown as SimulationDetail['scenario'] })
    expect(guessed(drafted())).toBe('')
    expect(guessed(drafted('Losing the team.'))).toContain('did not say what worries Priya, so')
    expect(guessed(drafted('Losing the team.', 'New joiners need help.'))).toContain(
      'did not say what Priya has against it or what worries Priya, so',
    )
  })

  it('says why when every conversation broke off', () => {
    const runs = [
      { error: 'Provider returned HTTP 500: out of memory' },
    ] as SimulationDetail['runs']
    const text = caveat(simulation({ runs_scored: 0, runs }))
    expect(text).toMatch(
      /^The first one broke off\. Provider returned HTTP 500: out of memory\. Simulated on/,
    )
    const stopped = simulation({ status: 'failed', runs_scored: 0, runs, error: 'Stopped early.' })
    expect(caveat(stopped)).not.toContain('The first one')
  })
})

describe('adding conversations', () => {
  const played = (count: number, status = 'completed') =>
    Array.from({ length: count }, () => ({ status })) as RunSummary[]

  it('suggests a number that is worth the wait', () => {
    const five = simulation({ runs_per_strategy: 5, runs_total: 10, runs: played(10) })
    expect(addition(five)).toEqual({ least: 6, suggested: 25 })
    const forty = simulation({ runs_per_strategy: 40, runs_total: 80, runs: played(80) })
    expect(addition(forty)).toEqual({ least: 41, suggested: 80 })
    const eighty = simulation({ runs_per_strategy: 80, runs_total: 160, runs: played(160) })
    expect(addition(eighty)).toEqual({ least: 81, suggested: 100 })
  })

  it('offers to complete what was stopped or broke off', () => {
    const stopped = simulation({ runs_per_strategy: 5, runs_total: 10, runs: played(3) })
    expect(addition(stopped)).toEqual({ least: 5, suggested: 5 })
    const runs = [...played(9), ...played(1, 'failed')]
    const broken = simulation({ runs_per_strategy: 100, runs_total: 10, runs })
    expect(addition(broken)).toEqual({ least: 100, suggested: 100 })
  })

  it('has nothing to offer at the limit', () => {
    const full = simulation({ runs_per_strategy: 100, runs_total: 200, runs: played(200) })
    expect(addition(full)).toBeUndefined()
  })
})

it('lists each reason for a missed goal once', () => {
  const run = (success: boolean | null, reason?: string) =>
    ({ success, turning_line: reason ? { reason } : null }) as RunSummary
  const runs = [
    run(false, 'Budget came up'),
    run(false, 'Budget came up'),
    run(true, 'Dana gave way'),
    run(false),
    run(null, 'Unclear'),
    run(false, 'Alex gave up'),
  ]
  expect(setbacks(runs).map((r) => r.turning_line.reason)).toEqual([
    'Budget came up',
    'Alex gave up',
  ])
})

describe('missed goals at the message limit', () => {
  const missed = (ended_naturally: boolean | null) => ({ success: false, ended_naturally })
  const limits = { max_turns: 12 }
  const report = (runs: object[]) =>
    simulation({
      runs: runs as RunSummary[],
      scenario: { limits } as SimulationDetail['scenario'],
    })

  it('says how many were not settled yet', () => {
    const met = { success: true, ended_naturally: false }
    expect(cutOff(report([missed(false), missed(true), missed(null), met]))).toBe(
      '1 of the 3 that missed the goal reached the limit of 12 messages before the conversation came to an end.',
    )
    expect(cutOff(report([missed(false), missed(false)]))).toMatch(/^Both that missed/)
    expect(cutOff(report([missed(false), missed(false), missed(false)]))).toMatch(
      /^All 3 that missed/,
    )
    expect(cutOff(report([missed(false)]))).toMatch(/^The one that missed/)
  })

  it('says nothing when all of them came to an end', () => {
    expect(cutOff(report([missed(true)]))).toBeUndefined()
    expect(cutOff(report([]))).toBeUndefined()
  })
})
