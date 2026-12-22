import { useQuery } from '@tanstack/react-query'
import { Link, Outlet } from '@tanstack/react-router'
import { Plus } from 'lucide-react'
import { Tooltip } from 'radix-ui'
import { queries } from '../api/client'
import type { SimulationSummary } from '../api/generated/types.gen'
import { buttonClass } from './Controls'
import { ScenarioIcon } from './ScenarioIcon'

const LISTED = 12

export function Shell() {
  return (
    <Tooltip.Provider delayDuration={80}>
      <div className="min-h-svh lg:grid lg:grid-cols-[16.5rem_1fr]">
        <header className="flex items-center justify-between gap-4 border-b border-line bg-surface px-5 py-3 lg:sticky lg:top-0 lg:h-svh lg:flex-col lg:items-stretch lg:justify-start lg:gap-6 lg:border-r lg:border-b-0 lg:px-4 lg:py-5">
          <Link to="/" className="flex items-center gap-2.5 rounded-lg lg:px-2">
            <Logo />
            <span className="text-lg font-semibold tracking-tight">convosim</span>
          </Link>
          <Link to="/" className={buttonClass('primary')}>
            <Plus className="size-4" aria-hidden="true" />
            New simulation
          </Link>
          <Recent />
        </header>
        <div className="min-w-0">
          <Outlet />
        </div>
      </div>
    </Tooltip.Provider>
  )
}

function Logo() {
  return (
    <span className="brand-gradient grid size-8 place-items-center rounded-[0.65rem]">
      <svg viewBox="0 0 20 20" className="size-5" aria-hidden="true">
        <rect x="2" y="4" width="10" height="4.5" rx="2.25" fill="white" />
        <rect x="8" y="11.5" width="10" height="4.5" rx="2.25" fill="white" fillOpacity="0.6" />
      </svg>
    </span>
  )
}

function Recent() {
  const { data = [] } = useQuery(queries.simulations)
  if (data.length === 0) return null
  return (
    <nav aria-label="Recent simulations" className="hidden min-h-0 grow flex-col lg:flex">
      <h2 className="px-2 pb-2 text-sm font-medium text-muted">Recent</h2>
      <ul className="-mx-1 min-h-0 space-y-0.5 overflow-y-auto px-1 py-0.5">
        {data.slice(0, LISTED).map((simulation) => (
          <li key={simulation.id}>
            <RecentLink simulation={simulation} />
          </li>
        ))}
      </ul>
    </nav>
  )
}

function RecentLink({ simulation }: { simulation: SimulationSummary }) {
  return (
    <Link
      to="/simulations/$simulationId"
      params={{ simulationId: simulation.id }}
      className="flex items-center gap-2.5 rounded-lg px-2 py-2 text-sm transition-colors hover:bg-sunken data-[status=active]:bg-brand-soft data-[status=active]:font-medium"
    >
      <ScenarioIcon id={simulation.template_id} className="size-4 shrink-0 text-muted" />
      <span className="min-w-0 grow truncate">{simulation.title}</span>
      {simulation.status === 'running' ? (
        <span className="size-2 shrink-0 animate-pulse rounded-full bg-brand" title="Running" />
      ) : (
        <span className="shrink-0 text-xs text-muted tabular-nums">
          {simulation.successes}/{simulation.runs_finished}
        </span>
      )}
    </Link>
  )
}
