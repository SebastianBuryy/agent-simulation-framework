import { describe, expect, it } from 'vitest'
import type { SimulationDetail } from '../api/generated/types.gen'
import { caveat, headline, tally } from './results'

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
    ...part,
  }) as SimulationDetail

describe('results', () => {
  it('counts only the conversations with a result', () => {
    const some = simulation({ runs_scored: 40, successes: 10 })
    expect(headline(some)).toBe('It worked 10 times in 40')
    expect(tally(some)).toBe('10 of 40 met')
    expect(caveat(some)).toContain('60 conversations got no result and are not counted.')
    expect(headline(simulation({ runs_scored: 40, successes: 40 }))).toBe('It worked every time')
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
        /^This broke off after 3 of 100 conversations\. Stopped early, .* Cannot reach ollama\. In simulation/,
      )
    }
  })

  it('says why when every conversation broke off', () => {
    const runs = [{ error: 'Provider returned HTTP 500: out of memory' }] as SimulationDetail['runs']
    const text = caveat(simulation({ runs_scored: 0, runs }))
    expect(text).toMatch(/^The first one broke off\. Provider returned HTTP 500: out of memory\. In/)
    const stopped = simulation({ status: 'failed', runs_scored: 0, runs, error: 'Stopped early.' })
    expect(caveat(stopped)).not.toContain('The first one')
  })
})
