// @vitest-environment node
import { expect, test } from 'vitest'
import { nightData } from '../../../demo/night'
import { night } from './night'

test('the front page shows the saved simulations', () => {
  // When this fails, run `npm run demo:night`.
  expect(night).toEqual(nightData())
})

test('every conversation is counted once', () => {
  expect(night.runs).toHaveLength(66)
  expect(night.approaches.map((a) => `${a.met} of ${a.of}`)).toEqual([
    '19 of 22',
    '16 of 22',
    '13 of 22',
  ])
  night.approaches.forEach((approach, index) => {
    const runs = night.runs.filter((run) => run.approach === index)
    expect(runs).toHaveLength(approach.of)
    expect(runs.filter((run) => run.ending === 'full_plan')).toHaveLength(approach.met)
  })
})
