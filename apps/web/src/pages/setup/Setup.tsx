import { useSuspenseQuery } from '@tanstack/react-query'
import { getRouteApi } from '@tanstack/react-router'
import { useState } from 'react'
import { queries } from '../../api/client'
import type { Persona, ParamValue } from '../../api/generated/types.gen'
import { Filled, isValid, type Values } from '../../components/Filled'
import { Page } from '../../components/Page'
import { Avatar, Card } from '../../components/Surface'
import { Details } from './Details'
import { RunPanel } from './RunPanel'

const route = getRouteApi('/rehearse/$templateId')

export function Setup() {
  const { templateId } = route.useParams()
  const { data: scenario } = useSuspenseQuery(queries.template(templateId))
  const { parameters, protagonist, counterparts, strategies } = scenario
  const [values, setValues] = useState<Values>(() =>
    Object.fromEntries(parameters.map((parameter) => [parameter.name, parameter.default])),
  )
  const invalid = parameters.filter((p) => !isValid(p, values[p.name] ?? p.default))

  return (
    <Page>
      <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">{scenario.title}</h1>
      <p className="mt-3 max-w-[72ch] text-lg text-muted">
        <Filled text={scenario.situation} values={values} />
      </p>
      <div className="mt-8 grid grid-cols-1 items-start gap-6 xl:grid-cols-[1fr_22rem]">
        <div className="min-w-0 space-y-6">
          {parameters.length > 0 && (
            <Card title="Your details" detail="Change these to match your own situation.">
              <Details
                parameters={parameters}
                values={values}
                onChange={(name: string, value: ParamValue) => {
                  setValues((current) => ({ ...current, [name]: value }))
                }}
              />
            </Card>
          )}
          <Card
            title="Approaches"
            detail="Each one is played out separately, so you can compare them."
          >
            <ul className={`grid auto-rows-fr gap-4 ${columnsFor(strategies.length)}`}>
              {strategies.map((strategy) => (
                <li key={strategy.name} className="rounded-xl bg-sunken p-5">
                  <h3 className="font-semibold">{strategy.name}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted">
                    <Filled text={strategy.instructions} values={values} />
                  </p>
                </li>
              ))}
            </ul>
          </Card>
          <Card title="People" detail="Nobody knows what is in anyone else’s private brief.">
            <ul className="divide-y divide-line">
              <Person person={protagonist} values={values} isYou />
              {counterparts.map((person) => (
                <Person key={person.name} person={person} values={values} />
              ))}
            </ul>
          </Card>
        </div>
        <RunPanel scenario={scenario} values={values} invalid={invalid} />
      </div>
    </Page>
  )
}

/** Fills the rows evenly: three across for three, two across for two or four. */
function columnsFor(count: number): string {
  return count % 3 === 0 ? 'md:grid-cols-3' : 'md:grid-cols-2'
}

function Person({
  person,
  values,
  isYou = false,
}: {
  person: Persona
  values: Values
  isYou?: boolean
}) {
  return (
    <li className="flex gap-4 py-5 first:pt-0 last:pb-0">
      <Avatar name={person.name} isYou={isYou} />
      <div className="min-w-0">
        <h3 className="font-semibold">
          {person.name}
          {isYou && ' (you)'}
          <span className="ml-2 font-normal text-muted">{person.role}</span>
        </h3>
        <p className="mt-1 max-w-[75ch] leading-relaxed">
          <Filled text={person.public_profile} values={values} />
        </p>
        <details className="group mt-2">
          <summary className="w-fit rounded text-sm font-medium text-brand-strong hover:underline">
            Private brief
          </summary>
          <p className="mt-2 max-w-[75ch] text-sm leading-relaxed text-muted">
            <Filled text={person.private_brief} values={values} />
          </p>
        </details>
      </div>
    </li>
  )
}
