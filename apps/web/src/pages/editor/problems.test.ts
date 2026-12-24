import { describe, expect, it } from 'vitest'
import type { Scenario } from '../../api/generated/types.gen'
import { findProblems, nextName } from './problems'

const named = (names: string[]) => names.map((name) => ({ name, instructions: '' }))
const scenario = (people: string[], approaches: string[], title = 'A title') => {
  const [you, ...others] = people.map((name) => ({ name }))
  return { title, protagonist: you, counterparts: others, strategies: named(approaches) } as Scenario
}

describe('findProblems', () => {
  it('has nothing to say about a scenario that can be saved', () => {
    expect(findProblems(scenario(['Alex', 'Tom'], ['One', 'Two']))).toEqual([])
  })

  it('names the title and every person or approach without a name', () => {
    const fields = findProblems(scenario(['Alex', ' '], ['One', ''], '')).map((p) => p.field)
    expect(fields).toEqual(['title', 'counterparts.0.name', 'strategies.1.name'])
  })

  it('points at both people who share a name, whatever its case', () => {
    const problems = findProblems(scenario(['Alex', 'Tom', 'alex '], ['One']))
    expect(problems.map((p) => p.field)).toEqual(['protagonist.name', 'counterparts.1.name'])
    expect(problems[1]?.message).toContain('two people are called Alex')
  })
})

describe('nextName', () => {
  it('skips the names that are still in use', () => {
    expect(nextName(named(['One', 'Two']))).toBe('Approach 3')
    expect(nextName(named(['Two', 'approach 3']))).toBe('Approach 4')
    expect(nextName(named(['Approach 4', 'Approach 5', 'One']))).toBe('Approach 6')
  })
})
