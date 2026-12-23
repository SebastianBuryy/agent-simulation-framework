import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { queries } from './client'
import type { ActiveRun, GetEventsResponse, SimulationDetail, Turn } from './generated/types.gen'

export type StreamEvent = GetEventsResponse

export type LiveState = {
  simulation: SimulationDetail
  active: Record<string, ActiveRun>
}

/** Identifies a turn. A note shares its index with the message that follows it. */
export const turnKey = ({ index, speaker }: Turn) => `${index} ${speaker}`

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
        successes: runs.filter((run) => run.success).length,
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

/** Follows a simulation from its current state until it ends. */
export function useLiveSimulation(id: string): LiveState | undefined {
  const client = useQueryClient()
  const [state, setState] = useState<LiveState>()

  useEffect(() => {
    const source = new EventSource(`/api/simulations/${encodeURIComponent(id)}/events`)
    source.onmessage = (message: MessageEvent<string>) => {
      const event = JSON.parse(message.data) as StreamEvent
      setState((current) => applyEvent(current, event))
      if (event.type === 'finished') {
        source.close()
        client.setQueryData(queries.simulation(id).queryKey, event.simulation)
        void client.invalidateQueries({ queryKey: queries.simulations.queryKey, exact: true })
      }
    }
    return () => {
      source.close()
    }
  }, [client, id])

  return state?.simulation.id === id ? state : undefined
}
