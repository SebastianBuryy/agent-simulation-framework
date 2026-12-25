import type { Scenario } from '../../api/generated/types.gen'

const MINIMUM = 'minimum_met'

/** Sets the least you would accept. It is judged like the goal. Without words there is none. */
export function withLeast(
  { outcomes }: Scenario,
  statement: string,
): Pick<Scenario, 'outcomes' | 'compromise'> {
  const others = outcomes.filter(({ name }) => name !== MINIMUM)
  const goal = others[0]
  if (!statement.trim() || !goal) return { outcomes: others, compromise: null }
  const description = `True if this holds by the end: ${statement}`
  return {
    outcomes: [...others, { ...goal, name: MINIMUM, description }],
    compromise: { statement, rule: { all_of: [{ outcome: MINIMUM, op: '==', value: true }], any_of: [] } },
  }
}
