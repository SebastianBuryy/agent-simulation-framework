import { useMutation, useQuery, useQueryClient, useSuspenseQuery } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { Play } from 'lucide-react'
import { useState } from 'react'
import { queries, startSimulation, type Source } from '../../api/client'
import type { ProviderInfo } from '../../api/generated/types.gen'
import { Button, Select, Slider } from '../../components/Controls'
import type { Values } from '../../components/Filled'
import { Card } from '../../components/Surface'
import { firstReady } from '../../lib/providers'
import { DEFAULT_CAP_USD, RunFacts } from './RunFacts'

const DEFAULT_RUNS = 5

export function RunPanel({
  source,
  strategies,
  parameters = {},
  problem: blocker,
  beforeStart,
}: {
  source: Source
  /** How many approaches there are. */
  strategies: number
  parameters?: Values
  /** Why it cannot start yet, if it cannot. */
  problem?: string
  beforeStart?: () => Promise<void>
}) {
  const { data: providers } = useSuspenseQuery(queries.providers)
  const [chosen, setChosen] = useState<string>()
  const provider = providers.find((p) => p.name === chosen) ?? firstReady(providers)
  const [wanted, setWanted] = useState(DEFAULT_RUNS)
  const runs = Math.min(wanted, provider?.max_runs_per_strategy ?? wanted)
  const navigate = useNavigate()
  const client = useQueryClient()

  const { data: estimate } = useQuery({
    ...queries.estimate(source, provider?.name ?? '', runs),
    enabled: provider !== undefined,
    placeholderData: (previous) => previous,
  })
  const start = useMutation({
    mutationFn: async (body: Parameters<typeof startSimulation>[0]) => {
      await beforeStart?.()
      return startSimulation(body)
    },
    onSuccess: async (simulation) => {
      void client.invalidateQueries({ queryKey: queries.simulations.queryKey, exact: true })
      await navigate({
        to: '/simulations/$simulationId',
        params: { simulationId: simulation.id },
      })
    },
  })
  if (!provider) return null

  const problem = blocker ?? provider.problem ?? start.error?.message

  return (
    <form
      aria-label="Run"
      className="xl:sticky xl:top-8"
      onSubmit={(event) => {
        event.preventDefault()
        start.mutate({
          ...source,
          parameters,
          provider: provider.name,
          runs_per_strategy: runs,
          max_cost_usd: provider.is_priced ? DEFAULT_CAP_USD : null,
        })
      }}
    >
      <Card title="Run the simulation">
        <div className="flex items-baseline justify-between gap-4">
          <span className="text-sm font-medium">Tries per approach</span>
          <output className="voice text-4xl">{runs}</output>
        </div>
        <Slider
          label="Tries per approach"
          value={runs}
          min={1}
          max={provider.max_runs_per_strategy}
          onChange={setWanted}
        />
        <Plan strategies={strategies} runs={runs} />

        <p className="mt-6 mb-1.5 text-sm font-medium">Model</p>
        <Select
          label="Model"
          value={provider.name}
          options={providers.map((option) => ({
            value: option.name,
            label: modelName(option),
            detail: option.problem ?? whereItRuns(option),
          }))}
          onChange={(name) => {
            setChosen(name)
            start.reset()
          }}
        />

        <div className="my-6">
          <RunFacts term="Conversations" estimate={estimate} />
        </div>
        {problem && (
          <p role="alert" className="mb-4 rounded-xl bg-bad-soft px-4 py-3 text-sm text-bad">
            {problem}
          </p>
        )}
        <Button
          type="submit"
          kind="primary"
          disabled={!provider.ready || blocker !== undefined || start.isPending}
          className="w-full py-3 text-base"
        >
          <Play className="size-4 fill-current" aria-hidden="true" />
          {start.isPending ? 'Starting' : 'Start simulation'}
        </Button>
      </Card>
    </form>
  )
}

/** Every conversation that will be played, one row per approach. */
function Plan({ strategies, runs }: { strategies: number; runs: number }) {
  // A hundred marks only fit side by side with hardly any space between them.
  const spacing = runs > 50 ? 'gap-px' : runs > 25 ? 'gap-0.5' : 'gap-1'
  const corners = runs > 25 ? 'rounded-[1px]' : 'rounded-[4px]'
  return (
    <div
      className="mt-3 space-y-1.5 forced-color-adjust-none"
      aria-hidden="true"
      data-testid="tries"
    >
      {Array.from({ length: strategies }, (_, row) => (
        <div key={row} className={`flex h-5 ${spacing}`}>
          {Array.from({ length: runs }, (_, index) => (
            <span key={index} className={`min-w-px grow basis-0 bg-accent/60 ${corners}`} />
          ))}
        </div>
      ))}
    </div>
  )
}

function modelName({ name, model }: ProviderInfo): string {
  return name === 'fake' ? 'Demo' : model
}

function whereItRuns({ name, kind }: ProviderInfo): string {
  if (name === 'fake') return 'Scripted replies, no model needed'
  return kind === 'local' ? 'On this computer' : `Hosted by ${name}`
}
