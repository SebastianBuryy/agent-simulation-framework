import { useMutation, useQueryClient, useSuspenseQuery } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'
import { createScenario, queries } from '../api/client'
import type { ScenarioSummary } from '../api/generated/types.gen'
import { Button } from '../components/Controls'
import { Portrait } from '../components/Portrait'
import { firstReady } from '../lib/providers'

/** Turns the user's own words into a scenario they can edit. */
export function Describe() {
  const { data: providers } = useSuspenseQuery(queries.providers)
  const provider = firstReady(providers)
  const [description, setDescription] = useState('')
  const navigate = useNavigate()
  const client = useQueryClient()
  const create = useMutation({
    mutationFn: createScenario,
    onSuccess: async (saved) => {
      client.setQueryData(queries.scenario(saved.id).queryKey, saved)
      void client.invalidateQueries({ queryKey: queries.scenarios.queryKey, exact: true })
      await navigate({ to: '/scenarios/$scenarioId', params: { scenarioId: saved.id } })
    },
  })
  return (
    <form
      aria-label="Describe your conversation"
      className="navy rounded-[1.75rem] p-6 sm:p-9"
      onSubmit={(event) => {
        event.preventDefault()
        if (provider) create.mutate({ description, provider: provider.name })
      }}
    >
      <label htmlFor="description" className="voice block text-[clamp(1.75rem,3vw,3rem)]">
        Describe your own
      </label>
      <textarea
        id="description"
        required
        rows={3}
        maxLength={4000}
        value={description}
        placeholder="My flatmate Tom owes me 340 euro for bills. I want it back by the end of January, without us falling out."
        onChange={(event) => {
          setDescription(event.target.value)
        }}
        className="mt-5 block w-full resize-none rounded-xl border border-white/25 bg-white/10 p-4 text-lg leading-relaxed text-white transition-colors [field-sizing:content] placeholder:text-white/65 focus:border-white focus:outline-none"
      />
      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-3">
        <Button type="submit" className="text-ink" disabled={create.isPending || !provider}>
          {create.isPending ? 'Working out who is involved' : 'Draft it'}
        </Button>
        <p className="text-sm text-white/80" role="status">
          {create.isPending
            ? 'This can take up to a minute.'
            : (create.error?.message ?? explain(provider?.name))}
        </p>
      </div>
    </form>
  )
}

function explain(provider: string | undefined): string {
  return provider === 'fake'
    ? 'No model is running, so you will get a ready-made example.'
    : 'Say who it is with, what you want and what stands in the way. You can edit everything after.'
}

export function OwnScenarios({ scenarios }: { scenarios: ScenarioSummary[] }) {
  if (scenarios.length === 0) return null
  return (
    <section className="mt-10">
      <h2 className="text-xl font-bold tracking-tight">Your scenarios</h2>
      <ul className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {scenarios.map(({ id, title, protagonist, counterparts }) => (
          <li key={id}>
            <Link
              to="/scenarios/$scenarioId"
              params={{ scenarioId: id }}
              className="flex h-full items-center gap-4 rounded-card border border-line bg-surface p-5 shadow-card transition duration-300 ease-out-soft hover:-translate-y-0.5 hover:shadow-lift"
            >
              <span className="flex -space-x-3">
                <Portrait name={protagonist.name} isYou className="size-12 ring-2 ring-white" />
                {counterparts.map((person) => (
                  <Portrait
                    key={person.name}
                    name={person.name}
                    className="size-12 ring-2 ring-white"
                  />
                ))}
              </span>
              <span className="min-w-0">
                <span className="block font-bold tracking-tight">{title}</span>
                <span className="block text-sm text-muted">
                  With {counterparts.map((person) => person.name).join(' and ')}
                </span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
