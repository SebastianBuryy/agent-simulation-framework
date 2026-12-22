import { useSuspenseQuery } from '@tanstack/react-query'
import { getRouteApi } from '@tanstack/react-router'
import { useState } from 'react'
import { queries } from '../api/client'
import type { ParamValue, Persona } from '../api/generated/types.gen'
import { blanksIn, Brief, isValid, type Values } from '../components/Brief'
import { Masthead } from '../components/Masthead'
import { lineFor } from '../lib/scenes'
import { StartBar } from './StartBar'

const route = getRouteApi('/rehearse/$templateId')

export function Setup() {
  const { templateId } = route.useParams()
  const { data: scenario } = useSuspenseQuery(queries.template(templateId))
  const parameters = scenario.parameters
  const [values, setValues] = useState<Values>(() =>
    Object.fromEntries(parameters.map((parameter) => [parameter.name, parameter.default])),
  )
  const invalid = parameters.filter((p) => !isValid(p, values[p.name] ?? p.default))

  const brief = (text: string) => (
    <Brief
      text={text}
      parameters={parameters}
      values={values}
      onChange={(name: string, value: ParamValue) => {
        setValues((current) => ({ ...current, [name]: value }))
      }}
    />
  )
  const openText = [
    scenario.situation,
    scenario.protagonist.private_brief,
    ...scenario.counterparts.map((person) => person.public_profile),
  ].join(' ')
  /** A brief opens by itself when it holds a blank that appears nowhere else. */
  const mustShow = (person: Persona) =>
    blanksIn(person.private_brief).some((name) => !blanksIn(openText).includes(name))

  return (
    <div data-scene={templateId} className="flex min-h-svh flex-col">
      <Masthead />
      <main className="page grow pb-24">
        <h1 className="voice max-w-[13ch] pt-[4vh] text-[clamp(3.2rem,10.5vw,11rem)]">
          “{lineFor(templateId, scenario.title)}”
        </h1>

        <div className="mt-[8vh] grid gap-x-6 lg:grid-cols-[2fr_10fr]">
          <p className="max-w-[40ch] text-2xl leading-snug font-medium sm:text-3xl lg:col-start-2">
            {brief(scenario.situation)}
          </p>
        </div>

        <section className="mt-[12vh] grid gap-6 lg:grid-cols-[2fr_10fr]">
          <h2 className="text-xl font-bold">You</h2>
          <div>
            <p className="max-w-[62ch] text-xl leading-relaxed sm:text-2xl sm:leading-relaxed">
              {brief(scenario.protagonist.private_brief)}
            </p>
            <p className="mt-5">
              Underlined parts are yours to change. Click one and type.
            </p>
          </div>
        </section>

        <section className="mt-[12vh]">
          <h2 className="voice text-5xl sm:text-7xl">Across from you</h2>
          {scenario.counterparts.map((person) => (
            <article key={person.name} className="mt-14 grid gap-x-6 gap-y-3 lg:grid-cols-[2fr_10fr]">
              <h3 className="text-xl leading-tight font-bold">
                {person.name}
                <span className="block font-normal">{person.role}</span>
              </h3>
              <div className="max-w-[62ch] text-xl leading-relaxed">
                <p>{brief(person.public_profile)}</p>
                <details className="mt-3" open={mustShow(person)}>
                  <summary className="w-fit font-semibold underline decoration-1 underline-offset-4">
                    What {person.name} isn’t telling you
                  </summary>
                  <p className="mt-4">{brief(person.private_brief)}</p>
                </details>
              </div>
            </article>
          ))}
        </section>

        <section className="mt-[12vh]">
          <h2 className="voice text-5xl sm:text-7xl">
            {scenario.strategies.length} ways to go about it
          </h2>
          <dl className="mt-12 grid gap-x-16 gap-y-10 md:grid-cols-2 md:[&>div:nth-child(even)]:mt-16">
            {scenario.strategies.map((strategy) => (
              <div key={strategy.name} className="max-w-[44ch]">
                <dt className="text-2xl font-bold tracking-tight sm:text-3xl">{strategy.name}</dt>
                <dd className="mt-2 text-lg leading-relaxed">{brief(strategy.instructions)}</dd>
              </div>
            ))}
          </dl>
        </section>
      </main>
      <StartBar scenario={scenario} values={values} invalid={invalid} />
    </div>
  )
}
