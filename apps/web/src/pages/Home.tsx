import { useSuspenseQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { ChevronRight } from 'lucide-react'
import { queries } from '../api/client'
import type { SimulationSummary, TemplateSummary } from '../api/generated/types.gen'
import { Page } from '../components/Page'
import { ScenarioIcon } from '../components/ScenarioIcon'
import { Avatar, Card } from '../components/Surface'
import { percent, when } from '../lib/format'

export function Home() {
  const { data: templates } = useSuspenseQuery(queries.templates)
  const { data: simulations } = useSuspenseQuery(queries.simulations)
  return (
    <Page>
      <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
        Which conversation is coming up?
      </h1>
      <p className="mt-3 max-w-[64ch] text-lg text-muted">
        Pick one to rehearse. Each approach is played out many times against simulated people, so
        you can see which holds up and where it breaks.
      </p>
      <ul className="mt-8 grid auto-rows-fr gap-5 md:grid-cols-2">
        {templates.map((template) => (
          <li key={template.id}>
            <Scenario template={template} />
          </li>
        ))}
      </ul>
      {simulations.length > 0 && (
        <Card title="Your simulations" className="mt-8">
          <ul className="-mx-3 -mb-3">
            {simulations.map((simulation) => (
              <li key={simulation.id}>
                <Past simulation={simulation} />
              </li>
            ))}
          </ul>
        </Card>
      )}
    </Page>
  )
}

function Scenario({ template }: { template: TemplateSummary }) {
  return (
    <Link
      to="/rehearse/$templateId"
      params={{ templateId: template.id }}
      className="group flex h-full flex-col rounded-card border border-line bg-surface p-6 shadow-card transition duration-200 ease-out-soft hover:-translate-y-0.5 hover:border-brand/40 hover:shadow-lift"
    >
      <span className="flex items-center gap-4">
        <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-brand-soft text-brand">
          <ScenarioIcon id={template.id} className="size-5.5" />
        </span>
        <span className="grow text-xl leading-tight font-semibold tracking-tight">
          {template.title}
        </span>
        <ChevronRight
          className="size-5 text-line-strong transition group-hover:translate-x-1 group-hover:text-brand"
          aria-hidden="true"
        />
      </span>
      <span className="mt-4 line-clamp-3 leading-relaxed text-muted">{template.situation}</span>
      <span className="mt-auto flex flex-wrap items-center gap-x-4 gap-y-2 pt-5 text-sm">
        <span className="flex items-center gap-2">
          <span className="flex -space-x-2 [&>span]:ring-2 [&>span]:ring-surface">
            {template.counterparts.map((person) => (
              <Avatar key={person.name} name={person.name} />
            ))}
          </span>
          {template.counterparts.map((person) => person.name).join(' and ')}
        </span>
        <span className="ml-auto text-muted">{template.strategies.length} approaches</span>
      </span>
    </Link>
  )
}

function Past({ simulation }: { simulation: SimulationSummary }) {
  const { status, successes, runs_finished: finished, runs_total: total } = simulation
  const isRunning = status === 'running'
  return (
    <Link
      to="/simulations/$simulationId"
      params={{ simulationId: simulation.id }}
      className="grid grid-cols-[1fr_auto] items-center gap-x-6 gap-y-1 rounded-xl px-3 py-3 transition-colors hover:bg-sunken md:grid-cols-[1.4fr_1fr_12rem_6.5rem]"
    >
      <span className="truncate font-medium">{simulation.title}</span>
      <span className="truncate text-sm text-muted max-md:row-start-2">
        {when(simulation.created_at)}
      </span>
      <span className="h-1.5 overflow-hidden rounded-full bg-line max-md:hidden" aria-hidden="true">
        <span
          className="block h-full rounded-full bg-brand"
          style={{ width: percent(isRunning ? finished / total : successes / (finished || 1)) }}
        />
      </span>
      <span className="text-right text-sm tabular-nums">
        {isRunning ? `Running, ${finished}/${total}` : `${successes} of ${finished} met`}
      </span>
    </Link>
  )
}
