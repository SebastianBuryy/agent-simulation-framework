import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { queries } from '../api/client'
import type { SimulationSummary } from '../api/generated/types.gen'
import { when } from '../lib/format'
import { lineFor } from '../lib/scenes'

export function History() {
  const { data } = useQuery(queries.simulations)
  return (
    <section id="earlier" className="page py-24 sm:py-32">
      <h2 className="voice text-5xl sm:text-7xl">Earlier runs</h2>
      {data?.length === 0 && (
        <p className="mt-8 max-w-[50ch] text-xl">
          Nothing here yet. Pick a sentence above, and every rehearsal you run is kept on this
          machine.
        </p>
      )}
      <ol className="mt-12">
        {data?.map((simulation) => (
          <li key={simulation.id}>
            <Entry simulation={simulation} />
          </li>
        ))}
      </ol>
    </section>
  )
}

function Entry({ simulation }: { simulation: SimulationSummary }) {
  const { successes, runs_finished: finished, status } = simulation
  return (
    <Link
      to="/simulations/$simulationId"
      params={{ simulationId: simulation.id }}
      className="group grid gap-x-8 gap-y-2 py-5 sm:grid-cols-[1fr_16rem_13rem] sm:items-center"
    >
      <span className="text-2xl font-semibold tracking-tight [font-stretch:88%] group-hover:underline group-hover:decoration-2 group-hover:underline-offset-4">
        {lineFor(simulation.template_id, simulation.title)}
      </span>
      <span
        data-scene={simulation.template_id}
        className="flex h-5 w-full overflow-hidden bg-ground!"
        aria-hidden="true"
      >
        <span
          className="bg-ink"
          style={{ width: `${finished ? (successes / finished) * 100 : 0}%` }}
        />
      </span>
      <span className="leading-snug">
        {status === 'running'
          ? 'Running now'
          : `${successes} of ${finished} met the goal${status === 'finished' ? '' : ', stopped early'}`}
        <time dateTime={simulation.created_at} className="block opacity-70">
          {when(simulation.created_at)}
        </time>
      </span>
    </Link>
  )
}
