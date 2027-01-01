import { describe, expect, test } from 'vitest'
import { clockAt, inkAt, type Rgb, skyAt } from './colours'
import { progressOf, stepAt, through } from './progress'

const light = (colour: Rgb) => {
  const [r, g, b] = colour.map((x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4))
  return 0.2126 * (r ?? 0) + 0.7152 * (g ?? 0) + 0.0722 * (b ?? 0)
}
const contrast = (a: Rgb, b: Rgb) => {
  const [high = 0, low = 0] = [light(a), light(b)].sort((x, y) => y - x)
  return (high + 0.05) / (low + 0.05)
}

describe('the night', () => {
  test('runs from 23:48 to half past eight', () => {
    expect(clockAt(0)).toBe('23:48')
    expect(clockAt(12)).toBe('00:00')
    expect(clockAt(522)).toBe('08:30')
  })

  // The minutes at which the sections come to rest. Quiet text is 88% of the ink.
  test.each([0, 14, 132, 262, 318, 338, 412, 455, 522])('text is readable at minute %i', (minute) => {
    const { top, middle, bottom } = skyAt(minute)
    for (const sky of [top, middle, bottom]) {
      const quiet = inkAt(minute).map((x, i) => x * 0.88 + (sky[i] ?? 0) * 0.12) as Rgb
      expect(contrast(quiet, sky)).toBeGreaterThan(4.5)
    }
  })

  test('stays the same after the last hour', () => {
    expect(skyAt(900)).toEqual(skyAt(522))
  })
})

describe('scrolling', () => {
  const stops = (scrolled: number) => [
    { top: -scrolled, stage: 0, minute: 0 },
    { top: 1000 - scrolled, stage: 1, minute: 14 },
    { top: 2000 - scrolled, stage: 2, minute: 132 },
  ]

  test('moves from one section to the next', () => {
    expect(progressOf(stops(0), 1000)).toEqual({ stage: 0, minute: 0 })
    expect(progressOf(stops(1000), 1000)).toEqual({ stage: 1, minute: 14 })
    expect(progressOf(stops(2000), 1000)).toEqual({ stage: 2, minute: 132 })
  })

  test('divides a pinned section into steps', () => {
    expect(through(100, 3000, 1000)).toBe(0)
    expect(through(-1000, 3000, 1000)).toBe(0.5)
    expect(through(-5000, 3000, 1000)).toBe(1)
    expect([0, 0.3, 0.99, 1].map((x) => stepAt(x, 4))).toEqual([0, 1, 3, 3])
  })
})
