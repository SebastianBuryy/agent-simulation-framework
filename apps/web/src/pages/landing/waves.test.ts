import { expect, test } from 'vitest'
import { night } from './night'
import { lanesOf, recording } from './waves'

test('every conversation is in the recording, as long as it took', () => {
  const bars = recording(night.runs)
  const seconds = night.runs.reduce((total, run) => total + run.seconds, 0)
  expect(Math.abs(bars.length * 4 - seconds)).toBeLessThan(seconds * 0.03)
  for (const { height } of bars) {
    expect(height).toBeGreaterThan(0)
    expect(height).toBeLessThanOrEqual(1)
  }
})

test('the lanes hold the same bars', () => {
  const bars = recording(night.runs)
  const lanes = lanesOf(bars, 6)
  expect(lanes).toHaveLength(6)
  expect(lanes.flat()).toEqual(bars)
})
