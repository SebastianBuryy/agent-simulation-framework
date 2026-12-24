import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { useState } from 'react'
import { queries, runMore } from '../../api/client'
import type { SimulationDetail } from '../../api/generated/types.gen'
import { Button, Slider } from '../../components/Controls'
import { Card } from '../../components/Surface'
import { DEFAULT_CAP_USD, RunFacts } from '../setup/RunFacts'

/** Adds conversations to a simulation that has ended. */
export function RunMore({
  simulation,
  least,
  suggested,
}: {
  simulation: SimulationDetail
  /** The lowest number of tries per approach that adds something. */
  least: number
  suggested: number
}) {
  const { id } = simulation
  const [tries, setTries] = useState(suggested)
  const client = useQueryClient()
  const { data: providers } = useQuery(queries.providers)
  const provider = providers?.find((p) => p.name === simulation.provider)
  const { data: estimate, error } = useQuery({
    ...queries.moreEstimate(id, tries),
    placeholderData: (previous) => previous,
  })
  const add = useMutation({
    mutationFn: () =>
      runMore(id, {
        runs_per_strategy: tries,
        max_cost_usd: provider?.is_priced ? DEFAULT_CAP_USD : null,
      }),
    onSuccess: (running) => {
      // Conversations that broke off are played again under the same address.
      client.removeQueries({ queryKey: [...queries.simulation(id).queryKey, 'runs'] })
      client.setQueryData(queries.simulation(id).queryKey, running)
      void client.invalidateQueries({ queryKey: queries.simulations.queryKey, exact: true })
    },
  })
  const problem = error?.message ?? provider?.problem ?? add.error?.message
  return (
    <form
      aria-label="Run more"
      onSubmit={(event) => {
        event.preventDefault()
        add.mutate()
      }}
    >
      <Card
        title="Run more"
        detail="The new conversations join these ones, with the same people, approaches and model. More tries make it easier to tell the approaches apart."
      >
        <div className="grid items-center gap-x-12 gap-y-6 lg:grid-cols-[1fr_20rem]">
          <div>
            <div className="flex items-baseline justify-between gap-4">
              <span className="text-sm font-medium">Tries per approach, in total</span>
              <output className="voice text-4xl">{tries}</output>
            </div>
            <Slider
              label="Tries per approach, in total"
              value={tries}
              // A slider needs two ends, also when only the last step is left.
              min={Math.min(least, 99)}
              max={100}
              onChange={(next) => {
                setTries(Math.max(least, next))
              }}
            />
          </div>
          <RunFacts term="New conversations" estimate={estimate} />
        </div>
        {problem && (
          <p role="alert" className="mt-6 rounded-xl bg-bad-soft px-4 py-3 text-sm text-bad">
            {problem}
          </p>
        )}
        <Button
          type="submit"
          kind="primary"
          className="mt-6"
          disabled={!provider?.ready || error !== null || add.isPending}
        >
          <Plus className="size-4" aria-hidden="true" />
          {add.isPending ? 'Starting' : 'Add conversations'}
        </Button>
      </Card>
    </form>
  )
}
