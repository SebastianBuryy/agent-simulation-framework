import { useSuspenseQuery } from '@tanstack/react-query'
import { getRouteApi } from '@tanstack/react-router'
import { queries } from '../../api/client'
import type { Persona, ParamValue } from '../../api/generated/types.gen'
import { Filled, isValid, type Values } from '../../components/Filled'
import { Banner, Page } from '../../components/Page'
import { Portrait } from '../../components/Portrait'
import { Card } from '../../components/Surface'
import { Versions } from '../../components/Traits'
import { useKept } from '../../components/useKept'
import { IS_DEMO } from '../../lib/demo'
import { lineFor } from '../../lib/lines'
import { usual } from '../../lib/traits'
import { Details } from './Details'
import { RunPanel } from './RunPanel'
import { SavedPanel } from './SavedPanel'

const route = getRouteApi('/rehearse/$templateId')

export function Setup() {
  const { templateId } = route.useParams()
  const { data: scenario } = useSuspenseQuery(queries.template(templateId))
  const { parameters, protagonist, counterparts, strategies } = scenario
  const [entered, setEntered] = useKept<Values>(`details of ${templateId}`, {})
  const values = Object.fromEntries(parameters.map((p) => [p.name, entered[p.name] ?? p.default]))
  const invalid = parameters.filter((p) => !isValid(p, values[p.name] ?? p.default))

  return (
    <Page scene={templateId}>
      <Banner title={lineFor(templateId, scenario.title)}>
        <p className="mt-5 max-w-[68ch] text-lg leading-relaxed">
          <Filled text={scenario.situation} values={values} />
        </p>
      </Banner>
      <div className="mt-6 grid grid-cols-1 items-start gap-6 xl:grid-cols-[1fr_22rem]">
        <div className="min-w-0 space-y-6">
          {parameters.length > 0 && !IS_DEMO && (
            <Card title="Your details" detail="Change these to match your own situation.">
              <Details
                parameters={parameters}
                values={values}
                onChange={(name: string, value: ParamValue) => {
                  setEntered({ ...entered, [name]: value })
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
                  <h3 className="text-lg font-bold tracking-tight">{strategy.name}</h3>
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
        {IS_DEMO ? (
          <SavedPanel templateId={templateId} />
        ) : (
          <RunPanel
            source={{ template_id: templateId }}
            strategies={strategies.length}
            parameters={values}
            problem={
              invalid.length > 0
                ? `Check ${invalid.map((parameter) => parameter.label.toLowerCase()).join(' and ')}.`
                : undefined
            }
          />
        )}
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
      <Portrait
        name={person.name}
        levels={usual(person.traits)}
        isYou={isYou}
        className="size-16"
      />
      <div className="min-w-0">
        <h3 className="font-semibold">
          {person.name}
          {isYou && ' (you)'} <span className="ml-1 font-normal text-muted">{person.role}</span>
        </h3>
        <p className="mt-1 max-w-[75ch] leading-relaxed">
          <Filled text={person.public_profile} values={values} />
        </p>
        {Object.keys(person.traits).length > 0 && (
          <div className="mt-4">
            <p className="mb-2 text-sm text-muted">
              Different every time. Some versions of {isYou ? 'you' : `${person.name} you may meet`}
              :
            </p>
            <Versions person={person.name} ranges={person.traits} />
          </div>
        )}
        <details className="group mt-3">
          <summary className="w-fit rounded text-sm font-medium text-accent-strong hover:underline">
            Private brief
          </summary>
          <p className="mt-2 max-w-[75ch] text-sm leading-relaxed text-muted">
            <Filled text={person.private_brief} values={values} />
          </p>
          {[person.reason, person.worry].filter(Boolean).map((text) => (
            <p key={text} className="mt-2 max-w-[75ch] text-sm leading-relaxed text-muted">
              <Filled text={text ?? ''} values={values} />
            </p>
          ))}
        </details>
      </div>
    </li>
  )
}
