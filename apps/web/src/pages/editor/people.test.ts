import { describe, expect, it } from 'vitest'
import type { Persona, Scenario } from '../../api/generated/types.gen'
import { withPerson } from './people'

const scenario = {
  counterparts: [{ name: 'Nuala' }, { name: 'Declan' }],
  outcomes: [{ name: 'goal_met', said_by: ['Nuala', 'Declan'] }, { name: 'ending' }],
} as Scenario

describe('withPerson', () => {
  it('keeps asking for the yes of someone who was renamed', () => {
    const { counterparts, outcomes } = withPerson(scenario, 1, { name: 'Dec' } as Persona)
    expect(counterparts.map(({ name }) => name)).toEqual(['Nuala', 'Dec'])
    expect(outcomes[0]?.said_by).toEqual(['Nuala', 'Dec'])
    expect(outcomes[1]).toEqual({ name: 'ending' })
  })
})
