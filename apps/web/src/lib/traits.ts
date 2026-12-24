import type { Persona } from '../api/generated/types.gen'

export const LEVELS = [1, 2, 3, 4, 5]

/** The traits in the order they are shown, with a word for each end and for each level. */
export const TRAITS = [
  { name: 'warmth', low: 'Cold', high: 'Warm', words: ['cold', 'reserved', '', 'friendly', 'warm'] },
  {
    name: 'patience',
    low: 'Short-tempered',
    high: 'Patient',
    words: ['short-tempered', 'impatient', '', 'patient', 'very patient'],
  },
  {
    name: 'openness',
    low: 'Set in their ways',
    high: 'Open-minded',
    words: ['set in their ways', 'hard to convince', '', 'open to ideas', 'open-minded'],
  },
  {
    name: 'directness',
    low: 'Drops hints',
    high: 'Blunt',
    words: ['evasive', 'diplomatic', '', 'direct', 'blunt'],
  },
] as const

export type TraitName = (typeof TRAITS)[number]['name']
export type Levels = Partial<Record<TraitName, number>>
export type Ranges = NonNullable<Persona['traits']>

/** What stands out about someone, such as “impatient, blunt”. Empty if nothing does. */
export function describe(levels: Levels): string {
  return TRAITS.map(({ name, words }) => words[(levels[name] ?? 3) - 1])
    .filter(Boolean)
    .join(', ')
}

/** The middle of each range: how someone usually is. */
export function usual(ranges: Ranges): Levels {
  return Object.fromEntries(
    Object.entries(ranges).map(([name, { low, high }]) => [name, Math.round((low + high) / 2)]),
  )
}

/** A few of the people the ranges allow, spread out so that the extremes are among them. */
export function versions(ranges: Ranges, count: number): Levels[] {
  return Array.from({ length: count }, (_, index) =>
    Object.fromEntries(
      TRAITS.flatMap(({ name }, row) => {
        const range = ranges[name]
        if (!range) return []
        const size = range.high - range.low + 1
        // A different step per trait keeps the traits from moving together. The extra step after
        // each full round keeps the next round from repeating it.
        const step = index * (row + 1) + row * 2 + Math.floor(index / size)
        return [[name, range.low + (step % size)]]
      }),
    ),
  )
}
