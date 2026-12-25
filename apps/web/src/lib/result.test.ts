import { expect, test } from 'vitest'
import type { RunSummary } from '../api/generated/types.gen'
import { resultOf } from './result'

const run = (success: boolean | null, compromise = false, status = 'completed') =>
  ({ success, compromise, status }) as RunSummary

test('a conversation meets the goal, ends in a compromise, or does neither', () => {
  expect(resultOf(run(true))).toBe('met')
  expect(resultOf(run(false, true))).toBe('compromise')
  expect(resultOf(run(false))).toBe('missed')
})

test('a conversation without a score has no result', () => {
  expect(resultOf(run(null))).toBe('unscored')
  expect(resultOf(run(false, true, 'failed'))).toBe('unscored')
})
