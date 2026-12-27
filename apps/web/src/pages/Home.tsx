import { useSuspenseQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { queries } from '../api/client'
import type { SimulationSummary, TurnMark } from '../api/generated/types.gen'
import { Page } from '../components/Page'
import { SceneCard, sceneCardClass } from '../components/SceneCard'
import { Card } from '../components/Surface'
import samples from '../data/samples.json'
import { when } from '../lib/format'
import { byOrder } from '../lib/lines'
import { Describe, OwnScenarios } from './Describe'
import { tally } from './results'

/** Real conversations, drawn on the scenario cards. */
const SAMPLES = samples as Record<string, TurnMark[][]>

export function Home() {
  const { data: templates } = useSuspenseQuery(queries.templates)
  const { data: simulations } = useSuspenseQuery(queries.simulations)
  const { data: own } = useSuspenseQuery(queries.scenarios)
  return (
    <Page>
      <div className="flex flex-wrap items-end justify-between gap-x-16 gap-y-4 pt-6 pb-9">
        <h1 className="voice max-w-[16ch] text-[clamp(2.75rem,5.4vw,5.5rem)]">
          Which conversation are you dreading?
        </h1>
        <p className="max-w-[46ch] text-lg leading-snug text-muted">
          Pick it, and rehearse it many times over with simulated people. See which approach holds
          up before you have the real one.
        </p>
      </div>
      <ul className="grid gap-5 lg:grid-cols-2">
        {templates.toSorted(byOrder).map((template) => (
          <li key={template.id}>
            <Link
              to="/rehearse/$templateId"
              params={{ templateId: template.id }}
              data-scene={template.id}
              className={sceneCardClass}
            >
              <SceneCard template={template} samples={SAMPLES[template.id] ?? []} />
            </Link>
          </li>
        ))}
      </ul>
      <div className="mt-5">
        <Describe />
      </div>
      <OwnScenarios scenarios={own} />
      <div id="past" className="scroll-mt-6 pt-8">
        <Card title="Past simulations">
          {simulations.length === 0 ? (
            <p className="text-sm text-muted">Nothing yet. What you run is kept here.</p>
          ) : (
            <ul className="-mx-3 -mb-2">
              {simulations.map((simulation) => (
                <li key={simulation.id}>
                  <Past simulation={simulation} />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </Page>
  )
}

function Past({ simulation }: { simulation: SimulationSummary }) {
  const { successes, compromises, runs_scored: scored, runs_total: total } = simulation
  return (
    <Link
      to="/simulations/$simulationId"
      params={{ simulationId: simulation.id }}
      className="grid grid-cols-[1fr_auto] items-center gap-x-8 gap-y-1 rounded-xl px-3 py-3 transition-colors hover:bg-sunken md:grid-cols-[1.2fr_0.8fr_1.4fr_7rem]"
    >
      <span className="truncate font-semibold">{simulation.title}</span>
      <span className="truncate text-sm text-muted max-md:row-start-2">
        {when(simulation.created_at)}
      </span>
      <span className="flex h-4 gap-px max-md:hidden" aria-hidden="true">
        {Array.from({ length: total }, (_, index) => (
          <span
            key={index}
            className={`max-w-6 grow rounded-[3px] ${index < successes ? 'bg-ink' : index < successes + compromises ? 'bg-surface ring-1 ring-ink ring-inset' : index < scored ? 'bg-unmet' : 'bg-line'}`}
          />
        ))}
      </span>
      <span className="text-right text-sm">{tally(simulation)}</span>
    </Link>
  )
}
