import { useMutation, useQuery, useQueryClient, useSuspenseQuery } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { useState } from 'react'
import { queries, startSimulation } from '../api/client'
import type { Parameter, ProviderInfo, Scenario } from '../api/generated/types.gen'
import type { Values } from '../components/Brief'
import { duration, money } from '../lib/format'

const DEFAULT_RUNS = 5
const DEFAULT_CAP_USD = 1

/** The strip along the bottom of the set-up page: how many, on which model, and go. */
export function StartBar({
  scenario,
  values,
  invalid,
}: {
  scenario: Scenario
  values: Values
  invalid: Parameter[]
}) {
  const { data: providers } = useSuspenseQuery(queries.providers)
  const [chosen, setChosen] = useState<string>()
  const provider = providers.find((p) => p.name === chosen) ?? firstReady(providers)
  const [wanted, setWanted] = useState(DEFAULT_RUNS)
  const runs = Math.min(wanted, provider?.max_runs_per_strategy ?? wanted)
  const navigate = useNavigate()
  const client = useQueryClient()

  const { data: estimate } = useQuery({
    ...queries.estimate(scenario.id, provider?.name ?? '', runs),
    enabled: provider !== undefined,
    placeholderData: (previous) => previous,
  })
  const start = useMutation({
    mutationFn: startSimulation,
    onSuccess: async (simulation) => {
      void client.invalidateQueries({ queryKey: queries.simulations.queryKey })
      await navigate({
        to: '/simulations/$simulationId',
        params: { simulationId: simulation.id },
      })
    },
  })
  if (!provider) return null

  const problem =
    invalid.length > 0
      ? `Check ${invalid.map((parameter) => parameter.label.toLowerCase()).join(' and ')}.`
      : (provider.problem ?? start.error?.message)
  const cost =
    estimate?.cost_usd == null ? 'cost unknown' : estimate.cost_usd > 0 ? money(estimate.cost_usd) : 'free'

  return (
    <form
      aria-label="Start"
      className="page sticky bottom-0 z-20 flex flex-wrap items-center gap-x-10 gap-y-3 bg-ink py-4 text-ground"
      onSubmit={(event) => {
        event.preventDefault()
        start.mutate({
          template_id: scenario.id,
          parameters: values,
          provider: provider.name,
          runs_per_strategy: runs,
          max_cost_usd: provider.is_priced ? DEFAULT_CAP_USD : null,
        })
      }}
    >
      <label className="flex items-center gap-3">
        <input
          type="range"
          min={1}
          max={provider.max_runs_per_strategy}
          value={runs}
          onChange={(event) => {
            setWanted(event.target.valueAsNumber)
          }}
          className="w-36 accent-ground"
        />
        <span className="w-40 leading-tight tabular-nums">
          {runs} {runs === 1 ? 'try' : 'tries'} per approach
        </span>
      </label>
      <label className="flex items-center gap-2">
        <span className="sr-only">Model</span>
        <select
          value={provider.name}
          onChange={(event) => {
            setChosen(event.target.value)
            start.reset()
          }}
          className="max-w-80 border-b-2 border-ground bg-ink py-1"
        >
          {providers.map((option) => (
            <option key={option.name} value={option.name}>
              {modelName(option)}
            </option>
          ))}
        </select>
      </label>
      <p className="min-w-48 grow leading-tight" role="status">
        {problem ??
          (estimate && (
            <>
              {estimate.runs} conversations, {duration(estimate.seconds)}, {cost}
              {provider.is_priced && `, stops at ${money(DEFAULT_CAP_USD)}`}
            </>
          ))}
      </p>
      <button
        type="submit"
        disabled={!provider.ready || invalid.length > 0 || start.isPending}
        className="bg-ground px-7 py-3 text-xl font-bold tracking-tight text-ink transition-[padding] duration-300 ease-voice hover:px-10 disabled:opacity-50 disabled:hover:px-7 max-sm:w-full"
      >
        {start.isPending ? 'Starting' : 'Start rehearsing'}
      </button>
    </form>
  )
}

function firstReady(providers: ProviderInfo[]): ProviderInfo | undefined {
  return providers.find((p) => p.ready && p.name !== 'fake') ?? providers.find((p) => p.ready)
}

function modelName({ name, model }: ProviderInfo): string {
  return name === 'fake' ? 'Demo, scripted replies' : name === 'ollama' ? `${model}, on this computer` : `${model}, ${name}`
}
