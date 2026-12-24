import type { Hint, Scenario, Strategy } from '../../api/generated/types.gen'

/** What has to be put right before the scenario can be saved, for every field it concerns. */
export function findProblems({ title, protagonist, counterparts, strategies }: Scenario): Hint[] {
  const people = [
    { field: 'protagonist.name', name: protagonist.name },
    ...counterparts.map(({ name }, index) => ({ field: `counterparts.${index}.name`, name })),
  ]
  const approaches = strategies.map(({ name }, index) => ({ field: `strategies.${index}.name`, name }))
  return [
    ...(title.trim() ? [] : [{ field: 'title', message: 'Not saved: the scenario needs a title.' }]),
    ...clashes(people, 'everyone', 'people'),
    ...clashes(approaches, 'every approach', 'approaches'),
  ]
}

type Named = { field: string; name: string }

function clashes(all: Named[], each: string, plural: string): Hint[] {
  const key = ({ name }: Named) => name.trim().toLowerCase()
  return all.flatMap((one) => {
    if (!key(one)) return [{ field: one.field, message: `Not saved: ${each} needs a name.` }]
    const same = all.filter((other) => key(other) === key(one))
    if (same.length === 1) return []
    const message = `Not saved: two ${plural} are called ${same[0]?.name}. Rename one of them.`
    return [{ field: one.field, message }]
  })
}

/** A name like “Approach 3” that no other approach has. */
export function nextName(strategies: Strategy[]): string {
  const taken = strategies.map(({ name }) => name.trim().toLowerCase())
  const numbers = strategies.map((_, index) => strategies.length + 1 + index)
  const free = numbers.find((number) => !taken.includes(`approach ${number}`))
  return `Approach ${free ?? strategies.length * 2 + 1}`
}
