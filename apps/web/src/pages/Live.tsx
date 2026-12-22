import { useMutation } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { Square } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { cancelSimulation } from '../api/client'
import { turnKey, type LiveState } from '../api/live'
import type { ActiveRun } from '../api/generated/types.gen'
import { Bubble, Typing } from '../components/Chat'
import { Button, Tip } from '../components/Controls'
import { Page } from '../components/Page'
import { Card } from '../components/Surface'
import { percent, runNumber } from '../lib/format'

/** Conversations shown at once. More than two cannot be followed. */
const SHOWN = 2

export function Live({ simulation, active }: LiveState) {
  const stop = useMutation({ mutationFn: cancelSimulation })
  const { scenario, runs_finished: finished, runs_total: total } = simulation
  const running = Object.values(active)
  return (
    <Page>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">{scenario.title}</h1>
          <p className="mt-1.5 text-muted" role="status">
            {finished === total
              ? 'All conversations are finished. Grouping what they objected to.'
              : `${finished} of ${total} conversations finished, on ${simulation.model}`}
          </p>
        </div>
        <Button
          disabled={stop.isPending}
          onClick={() => {
            stop.mutate(simulation.id)
          }}
        >
          <Square className="size-3.5 fill-current" aria-hidden="true" />
          {stop.isPending ? 'Stopping' : 'Stop here'}
        </Button>
      </div>
      <div className="mt-5 h-2 overflow-hidden rounded-full bg-line" aria-hidden="true">
        <div
          className="brand-gradient h-full rounded-full transition-[width] duration-700 ease-out-soft"
          style={{ width: percent(finished / total) }}
        />
      </div>

      <div className="mt-6 grid grid-cols-1 items-start gap-6 xl:grid-cols-[1fr_20rem]">
        <div className="grid min-w-0 grid-cols-1 gap-6 lg:grid-cols-2">
          {running.slice(0, SHOWN).map((run) => (
            <Conversation key={run.id} run={run} protagonist={scenario.protagonist.name} />
          ))}
        </div>
        <Card title="So far">
          <ul className="grid gap-5 sm:grid-cols-2 xl:grid-cols-1">
            {scenario.strategies.map(({ name }) => (
              <Tally key={name} strategy={name} simulation={simulation} running={running} />
            ))}
          </ul>
        </Card>
      </div>
    </Page>
  )
}

function Conversation({ run, protagonist }: { run: ActiveRun; protagonist: string }) {
  const list = useRef<HTMLOListElement>(null)
  const count = run.turns.length
  useEffect(() => {
    list.current?.scrollTo({ top: list.current.scrollHeight, behavior: 'smooth' })
  }, [count])
  return (
    <section className="flex h-[max(30rem,calc(100svh-13.5rem))] min-w-0 flex-col overflow-hidden rounded-card border border-line bg-surface shadow-card">
      <h2 className="flex items-center gap-2.5 border-b border-line px-5 py-3.5 font-semibold">
        <span className="size-2 animate-pulse rounded-full bg-brand" aria-hidden="true" />
        {run.strategy}
        <span className="ml-auto text-sm font-normal text-muted">Try {runNumber(run.id)}</span>
      </h2>
      <ol
        ref={list}
        tabIndex={0}
        aria-label={`${run.strategy}, messages`}
        className="grow space-y-5 overflow-x-hidden overflow-y-auto p-5"
      >
        {run.turns.map((turn) => (
          <Bubble key={turnKey(turn)} turn={turn} isYou={turn.speaker === protagonist} />
        ))}
        <Typing />
      </ol>
    </section>
  )
}

/** One approach's conversations as a row of blocks that fill in as they finish. */
function Tally({
  strategy,
  simulation,
  running,
}: {
  strategy: string
  simulation: LiveState['simulation']
  running: ActiveRun[]
}) {
  const runs = simulation.runs.filter((run) => run.strategy === strategy)
  const now = running.filter((run) => run.strategy === strategy).length
  const waiting = Math.max(0, simulation.runs_per_strategy - runs.length - now)
  const met = runs.filter((run) => run.success).length
  return (
    <li>
      <p className="flex items-baseline justify-between gap-3 text-sm">
        <span className="font-medium">{strategy}</span>
        <span className="text-muted tabular-nums">
          {runs.length === 0 ? 'None finished' : `${met} of ${runs.length} met`}
        </span>
      </p>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {runs.map((run) => {
          const text = `Try ${runNumber(run.id)}, ${run.success ? 'goal met' : 'goal not met'}`
          return (
            <Tip key={run.id} content={`${text}. Open it to read the conversation.`}>
              <Link
                to="/simulations/$simulationId/$runId"
                params={{ simulationId: simulation.id, runId: run.id }}
                aria-label={`${strategy}, ${text}`}
                className={`h-6 min-w-6 grow basis-6 rounded-md transition hover:brightness-110 ${run.success ? 'bg-met' : 'bg-unmet'}`}
              />
            </Tip>
          )
        })}
        {Array.from({ length: now }, (_, index) => (
          <span
            key={index}
            className="h-6 min-w-6 grow basis-6 animate-pulse rounded-md bg-brand/25"
          />
        ))}
        {Array.from({ length: waiting }, (_, index) => (
          <span
            key={index}
            className="h-6 min-w-6 grow basis-6 rounded-md border border-dashed border-line-strong"
          />
        ))}
      </div>
    </li>
  )
}
