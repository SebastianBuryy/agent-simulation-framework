import type { Persona, Scenario } from '../../api/generated/types.gen'

/** Replaces one of the others. Outcomes that need their word follow a change of name. */
export function withPerson(
  { counterparts, outcomes }: Scenario,
  index: number,
  person: Persona,
): Pick<Scenario, 'counterparts' | 'outcomes'> {
  const before = counterparts[index]?.name
  return {
    counterparts: counterparts.map((other, i) => (i === index ? person : other)),
    outcomes: outcomes.map((outcome) =>
      outcome.said_by
        ? { ...outcome, said_by: outcome.said_by.map((n) => (n === before ? person.name : n)) }
        : outcome,
    ),
  }
}
