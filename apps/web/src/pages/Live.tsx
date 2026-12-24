import { useMutation } from '@tanstack/react-query'
import { Square } from 'lucide-react'
import { memo, useEffect, useRef, useState } from 'react'
import { cancelSimulation } from '../api/client'
import type { ActiveRun } from '../api/generated/types.gen'
import { turnKey, type LiveState } from '../api/live'
import { Bubble, Typing } from '../components/Chat'
import { Button } from '../components/Controls'
import { Overview } from '../components/Overview'
import { Banner, Page } from '../components/Page'
import { modelName, runNumber } from '../lib/format'
import { lineFor } from '../lib/lines'

/** All conversations as growing figures, next to the words of the one being followed. */
export function Live({ simulation, active }: LiveState) {
  const stop = useMutation({ mutationFn: cancelSimulation })
  const [chosen, setChosen] = useState<string>()
  const { scenario, runs_finished: finished, runs_total: total } = simulation
  const running = Object.values(active)
  // When the followed conversation ends, move on to the one that started last.
  const followed = running.find((run) => run.id === chosen) ?? running.at(-1)
  if (followed && chosen !== followed.id) setChosen(followed.id)
  return (
    <Page scene={simulation.template_id}>
      <Banner
        isCompact
        title={lineFor(simulation.template_id, scenario.title)}
        aside={
          <Button
            disabled={stop.isPending}
            onClick={() => {
              stop.mutate(simulation.id)
            }}
          >
            <Square className="size-3.5 fill-current" aria-hidden="true" />
            {stop.isPending ? 'Stopping' : 'Stop here'}
          </Button>
        }
      >
        <p className="mt-3" role="status">
          {finished === total
            ? 'All conversations are finished. Grouping what they objected to.'
            : `${finished} of ${total} conversations finished, on ${modelName(simulation.model)}`}
        </p>
      </Banner>
      <div className="mt-6 grid grid-cols-1 items-start gap-6 xl:grid-cols-[1fr_27rem]">
        <Overview
          simulation={simulation}
          strategies={scenario.strategies.map((strategy) => strategy.name)}
          following={{ active: running, followed: followed?.id, onFollow: setChosen }}
        />
        {followed && (
          <Conversation
            key={followed.id}
            run={followed}
            protagonist={scenario.protagonist.name}
          />
        )}
      </div>
    </Page>
  )
}

/** Messages in other conversations leave this one alone. */
const Conversation = memo(function Conversation({
  run,
  protagonist,
}: {
  run: ActiveRun
  protagonist: string
}) {
  const list = useRef<HTMLOListElement>(null)
  const count = run.turns.length
  useEffect(() => {
    list.current?.scrollTo({ top: list.current.scrollHeight, behavior: 'smooth' })
  }, [count])
  return (
    <section className="flex h-[min(44rem,calc(100svh-3rem))] xl:h-[max(30rem,calc(100svh-17.5rem))] min-w-0 flex-col overflow-hidden rounded-card border border-line bg-surface shadow-card xl:sticky xl:top-6">
      <h2 className="flex items-center gap-2.5 border-b border-line px-5 py-4 font-bold tracking-tight">
        <span className="size-2 animate-pulse rounded-full bg-accent" aria-hidden="true" />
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
          <Bubble
            key={turnKey(turn)}
            turn={turn}
            isYou={turn.speaker === protagonist}
            levels={run.traits[turn.speaker]}
          />
        ))}
        <Typing />
      </ol>
    </section>
  )
})
