import { describe as group, expect, it } from 'vitest'
import { describe, usual, versions } from './traits'

const ranges = { warmth: { low: 1, high: 5 }, patience: { low: 2, high: 2 } }

group('traits', () => {
  it('names only what stands out', () => {
    expect(describe({ warmth: 3, patience: 2, directness: 5 })).toBe('impatient, blunt')
    expect(describe({})).toBe('')
  })

  it('takes the middle of a range as usual', () => {
    expect(usual(ranges)).toEqual({ warmth: 3, patience: 2 })
  })

  it('shows versions that stay inside the ranges and cover them', () => {
    const people = versions(ranges, 5)
    expect(new Set(people.map((person) => person.warmth))).toEqual(new Set([1, 2, 3, 4, 5]))
    expect(people.every((person) => person.patience === 2)).toBe(true)
    expect(people.every((person) => person.openness === undefined)).toBe(true)
  })

  it('shows no version twice while there are others left', () => {
    const range = { low: 2, high: 4 }
    const people = versions({ warmth: range, patience: range, openness: range, directness: range }, 6)
    expect(new Set(people.map((person) => JSON.stringify(person))).size).toBe(6)
  })

  it('does not move two traits together', () => {
    const people = versions({ warmth: { low: 2, high: 4 }, directness: { low: 2, high: 4 } }, 6)
    expect(new Set(people.map((person) => JSON.stringify(person))).size).toBe(6)
  })

  it('shows fewer when there are no others', () => {
    expect(versions({ warmth: { low: 2, high: 3 } }, 6)).toHaveLength(2)
  })
})
