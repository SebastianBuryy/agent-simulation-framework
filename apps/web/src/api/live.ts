import { useQueryClient, useSuspenseQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { queries } from './client'
import type { ActiveRun, GetEventsResponse, SimulationDetail, Turn } from './generated/types.gen'

/** The browser waits this long too before it opens a dropped stream again. */
const RETRY_MS = 3000

export type StreamEvent = GetEventsResponse

export type LiveState = {
  simulation: SimulationDetail
  active: Record<string, ActiveRun>
}

/** Identifies a turn. Notes share their index with each other and with the next message. */
export const turnKey = ({ index, speaker, text }: Turn) => `${index} ${speaker} ${text}`

/** Applies one event. Events that overlap with the snapshot are harmless. */
export function applyEvent(
  state: LiveState | undefined,
  event: StreamEvent,
): LiveState | undefined {
  if (event.type === 'snapshot') {
    return {
      simulation: event.simulation,
      active: Object.fromEntries(event.active.map((run) => [run.id, run])),
    }
  }
  if (event.type === 'finished') return { simulation: event.simulation, active: {} }
  if (!state) return state
  const { simulation, active } = state

  if (event.type === 'run_finished') {
    const runs = [...simulation.runs.filter((run) => run.id !== event.run.id), event.run]
    const rest = Object.fromEntries(Object.entries(active).filter(([id]) => id !== event.run.id))
    return {
      simulation: {
        ...simulation,
        runs,
        runs_finished: runs.length,
        runs_scored: runs.filter((run) => run.success !== null).length,
        successes: runs.filter((run) => run.success).length,
        compromises: runs.filter((run) => run.compromise).length,
        report: event.report,
      },
      active: rest,
    }
  }

  if (simulation.runs.some((run) => run.id === event.run_id)) return state
  if (event.type === 'run_started') {
    const started = active[event.run_id] ?? {
      id: event.run_id,
      strategy: event.strategy,
      traits: event.traits,
      turns: [],
    }
    return { simulation, active: { ...active, [event.run_id]: started } }
  }
  const run = active[event.run_id]
  if (!run || run.turns.some((turn) => turnKey(turn) === turnKey(event.turn))) return state
  return {
    simulation,
    active: { ...active, [run.id]: { ...run, turns: [...run.turns, event.turn] } },
  }
}

/** Passes on every event until it is told to stop. Returns the function that stops it. */
function listen(id: string, onEvent: (event: StreamEvent) => void): () => void {
  let source: EventSource
  let retry: ReturnType<typeof setTimeout>
  function open() {
    source = new EventSource(`/api/simulations/${encodeURIComponent(id)}/events`)
    source.onmessage = (message: MessageEvent<string>) => {
      onEvent(JSON.parse(message.data) as StreamEvent)
    }
    source.onerror = () => {
      // The browser gives up for good when a restarting server answers with an error.
      if (source.readyState === EventSource.CLOSED) retry = setTimeout(open, RETRY_MS)
    }
  }
  open()
  return () => {
    clearTimeout(retry)
    source.close()
  }
}

/** Follows a simulation until it ends. One that has ended is shown as the route loaded it. */
export function useLiveSimulation(id: string): LiveState | undefined {
  const client = useQueryClient()
  const { data: loaded } = useSuspenseQuery(queries.simulation(id))
  const isRunning = loaded.status === 'running'
  const [state, setState] = useState<LiveState>()

  useEffect(() => {
    if (!isRunning) return
    return listen(id, (event) => {
      setState((current) => applyEvent(current, event))
      if (event.type === 'finished') {
        client.setQueryData(queries.simulation(id).queryKey, event.simulation)
        void client.invalidateQueries({ queryKey: queries.simulations.queryKey, exact: true })
      }
    })
  }, [client, id, isRunning])

  if (!isRunning) return { simulation: loaded, active: {} }
  return state?.simulation.id === id ? state : undefined
}
