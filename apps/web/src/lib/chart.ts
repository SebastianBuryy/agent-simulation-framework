/** Pure arithmetic behind the charts. */

import type { RunSummary, Scenario } from '../api/generated/types.gen'

export type Dot<T> = { item: T; at: number; level: number }

/**
 * Places items along a 0 to 1 axis. Items that share a bin get levels 0, 1, -1, 2, -2
 * and so on, so that a chart can stack them around its centre line.
 */
export function stackDots<T>(
  items: T[],
  valueOf: (item: T) => number,
  { min, max, bins }: { min: number; max: number; bins: number },
): Dot<T>[] {
  const taken = new Map<number, number>()
  return items.map((item) => {
    const share = max > min ? (valueOf(item) - min) / (max - min) : 0
    const bin = Math.round(share * bins)
    const nth = taken.get(bin) ?? 0
    taken.set(bin, nth + 1)
    const step = Math.ceil(nth / 2)
    return { item, at: bin / bins, level: nth % 2 === 1 ? step : step === 0 ? 0 : -step }
  })
}

/** Round axis values from at or below `min` to at or above `max`. */
export function niceTicks(min: number, max: number): number[] {
  if (min === max) return [min, min + 1]
  const rough = (max - min) / 4
  const magnitude = 10 ** Math.floor(Math.log10(rough))
  const step = ([1, 2, 5, 10].find((m) => m * magnitude >= rough) ?? 10) * magnitude
  const first = Math.floor(min / step)
  const last = Math.ceil(max / step)
  return Array.from({ length: last - first + 1 }, (_, index) =>
    Number(((first + index) * step).toPrecision(12)),
  )
}

/** The number an outcome has to reach for the goal to be met, if the rule sets one. */
export function targetFor(scenario: Scenario, outcome: string): number | undefined {
  const { all_of, any_of } = scenario.success_rule
  const condition = [...all_of, ...any_of].find((c) => c.outcome === outcome && c.op !== '!=')
  if (!condition) return undefined
  const { value } = condition
  const resolved =
    typeof value === 'object' && 'param' in value ? scenario.parameter_values[value.param] : value
  return typeof resolved === 'number' ? resolved : undefined
}

export function mean(values: number[]): number {
  return values.length === 0 ? 0 : values.reduce((sum, value) => sum + value, 0) / values.length
}

export const isScored = (run: RunSummary) => run.status === 'completed' && run.success !== null
