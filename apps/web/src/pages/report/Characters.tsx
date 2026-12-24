import type { ReactNode } from 'react'
import type { Persona, RunSummary, SimulationDetail } from '../../api/generated/types.gen'
import { Tip } from '../../components/Controls'
import { Portrait } from '../../components/Portrait'
import { Card } from '../../components/Surface'
import { percent } from '../../lib/format'
import { LEVELS, TRAITS, type TraitName } from '../../lib/traits'

const FEW = 5

/** How often the goal was met with each version of you and of the other side. */
export function Characters({
  simulation,
  runs,
}: {
  simulation: SimulationDetail
  runs: RunSummary[]
}) {
  const { protagonist, counterparts } = simulation.scenario
  const people = [protagonist, ...counterparts]
    .map((person) => ({ person, traits: varying(person) }))
    .filter(({ traits }) => traits.length > 0)
  if (people.length === 0) return null
  return (
    <>
      {people.map(({ person, traits }) => (
        <Card
          key={person.name}
          title={person === protagonist ? 'How you came across' : `Which ${person.name} you met`}
          detail={`Every conversation had a slightly different ${person === protagonist ? 'version of you' : person.name}. The bars show how often the goal was met with each. Small groups swing by chance, and faded ones rest on fewer than ${FEW} conversations.`}
        >
          <div className="grid gap-x-14 gap-y-10 lg:grid-cols-2">
            {traits.map(({ name, low, high }) => (
              <Trait key={name} name={name} ends={[low, high]} person={person} runs={runs} />
            ))}
          </div>
        </Card>
      ))}
    </>
  )
}

function varying(person: Persona) {
  return TRAITS.filter(({ name }) => {
    const range = person.traits[name]
    return range !== undefined && range.low < range.high
  })
}

function Trait({
  name,
  ends,
  person,
  runs,
}: {
  name: TraitName
  ends: [string, string]
  person: Persona
  runs: RunSummary[]
}) {
  const { low, high } = person.traits[name] ?? { low: 1, high: 5 }
  return (
    <section aria-label={`${person.name}, ${name}`}>
      <ol className="grid grid-cols-5 gap-2">
        {LEVELS.map((level) => (
          <Level
            key={level}
            face={<Portrait name={person.name} levels={{ [name]: level }} className="size-14" />}
            isPossible={level >= low && level <= high}
            runs={runs.filter((run) => run.traits[person.name]?.[name] === level)}
          />
        ))}
      </ol>
      <p className="mt-3 flex justify-between border-t border-line pt-2 text-sm font-medium">
        <span>{ends[0]}</span>
        <span>{ends[1]}</span>
      </p>
    </section>
  )
}

function Level({
  face,
  isPossible,
  runs,
}: {
  face: ReactNode
  isPossible: boolean
  runs: RunSummary[]
}) {
  const met = runs.filter((run) => run.success).length
  const share = runs.length === 0 ? 0 : met / runs.length
  const text = runs.length === 0 ? 'Never came up' : `Goal met in ${met} of ${runs.length}`
  if (!isPossible) return <li aria-hidden="true" />
  return (
    <li className="flex flex-col items-center gap-2">
      <Tip content={runs.length === 0 ? text : `${text}, ${percent(share)}`}>
        <div
          role="img"
          tabIndex={0}
          aria-label={text}
          className="drawn flex h-24 w-full max-w-14 items-end overflow-hidden rounded-lg bg-sunken"
        >
          <div
            className={`w-full rounded-t-[4px] bg-ink transition-[height] duration-500 ease-out-soft ${runs.length < FEW ? 'opacity-45' : ''}`}
            style={{ height: percent(share) }}
          />
        </div>
      </Tip>
      <span className="text-xs text-muted">{runs.length === 0 ? '–' : `${met} of ${runs.length}`}</span>
      {face}
    </li>
  )
}
