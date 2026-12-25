import { describe, expect, it } from 'vitest'
import type { Scenario } from '../../api/generated/types.gen'
import { withLeast } from './least'

const goal = { name: 'goal_met', description: 'True if all.', type: 'boolean', said_by: ['A', 'B'] }
const scenario = { outcomes: [goal, { name: 'ending' }] } as Scenario

describe('withLeast', () => {
  it('scores the least you would accept like the goal, with the same people', () => {
    const { outcomes, compromise } = withLeast(scenario, 'Tom pays half')
    expect(compromise?.statement).toBe('Tom pays half')
    expect(compromise?.rule.all_of?.[0]).toMatchObject({ outcome: 'minimum_met', value: true })
    expect(outcomes.map(({ name }) => name)).toEqual(['goal_met', 'ending', 'minimum_met'])
    expect(outcomes[2]).toMatchObject({ type: 'boolean', said_by: ['A', 'B'] })
    expect(outcomes[2]?.description).toContain('Tom pays half')
  })

  it('replaces the old one, and takes it out when nothing is left', () => {
    const once = { ...scenario, ...withLeast(scenario, 'Half') }
    const twice = { ...scenario, ...withLeast(once, 'A third') }
    expect(twice.outcomes).toHaveLength(3)
    expect(twice.outcomes[2]?.description).toContain('A third')
    expect(withLeast(twice, '  ')).toEqual({ outcomes: scenario.outcomes, compromise: null })
  })
})
