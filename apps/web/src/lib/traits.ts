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

/** A few of the people the ranges allow, all different, starting with the furthest apart. */
export function versions(ranges: Ranges, count: number): Levels[] {
  let left: Levels[] = [{}]
  for (const { name } of TRAITS) {
    const range = ranges[name]
    if (!range) continue
    const levels = Array.from({ length: range.high - range.low + 1 }, (_, step) => range.low + step)
    left = left.flatMap((person) => levels.map((level) => ({ ...person, [name]: level })))
  }
  const shown: Levels[] = []
  while (shown.length < count && left.length > 0) {
    const next = left.reduce((best, person) =>
      nearest(person, shown) > nearest(best, shown) ? person : best,
    )
    shown.push(next)
    left = left.filter((person) => person !== next)
  }
  return shown
}

/** How far someone is from the most similar person in `others`. */
function nearest(person: Levels, others: Levels[]): number {
  return Math.min(
    ...others.map((other) =>
      TRAITS.reduce((sum, { name }) => sum + ((person[name] ?? 0) - (other[name] ?? 0)) ** 2, 0),
    ),
  )
}
