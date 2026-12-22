import { expect, test } from 'vitest'
import { niceTicks, stackDots, targetFor } from './chart'
import type { Scenario } from '../api/generated/types.gen'

test('dots that would overlap are stacked around the centre line', () => {
  const dots = stackDots([5, 5, 5, 9], (value) => value, { min: 0, max: 10, bins: 20 })
  expect(dots.map((dot) => dot.level)).toEqual([0, 1, -1, 0])
  expect(new Set(dots.slice(0, 3).map((dot) => dot.at)).size).toBe(1)
})

test('ticks are round numbers that cover the data', () => {
  expect(niceTicks(0, 17)).toEqual([0, 5, 10, 15, 20])
  expect(niceTicks(0, 0)).toEqual([0, 1])
})

test('the target comes from the success rule, through its parameter', () => {
  const scenario = {
    parameter_values: { goal: 12 },
    success_rule: {
      all_of: [
        { outcome: 'agreed', op: '==', value: true },
        { outcome: 'raise', op: '>=', value: { param: 'goal' } },
      ],
      any_of: [],
    },
  } as unknown as Scenario
  expect(targetFor(scenario, 'raise')).toBe(12)
  expect(targetFor(scenario, 'agreed')).toBeUndefined()
})
