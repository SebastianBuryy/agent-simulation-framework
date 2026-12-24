import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { queries } from './client'
import type { SimulationDetail } from './generated/types.gen'
import { useLiveSimulation, type StreamEvent } from './live'

/** Stands in for the browser's connection, which the tests control. */
class FakeSource {
  static readonly CLOSED = 2
  static opened: FakeSource[] = []
  readyState = 1
  onmessage?: (message: { data: string }) => void
  onerror?: () => void
  constructor() {
    FakeSource.opened.push(this)
  }
  close() {
    this.readyState = FakeSource.CLOSED
  }
  send(event: StreamEvent) {
    act(() => this.onmessage?.({ data: JSON.stringify(event) }))
  }
  refuse() {
    this.readyState = FakeSource.CLOSED
    act(() => this.onerror?.())
  }
}

const simulation = (status: SimulationDetail['status']) =>
  ({ id: 'a', status, runs: [], runs_finished: 0, successes: 0 }) as unknown as SimulationDetail

function follow(loaded: SimulationDetail) {
  const client = new QueryClient()
  client.setQueryData(queries.simulation('a').queryKey, loaded)
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  return renderHook(() => useLiveSimulation('a'), { wrapper })
}

beforeEach(() => {
  vi.useFakeTimers()
  FakeSource.opened = []
  vi.stubGlobal('EventSource', FakeSource)
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

it('shows an ended simulation at once, without opening a stream', () => {
  const { result } = follow(simulation('finished'))
  expect(result.current?.simulation.status).toBe('finished')
  expect(FakeSource.opened).toHaveLength(0)
})

it('follows a running simulation until it ends', () => {
  const { result } = follow(simulation('running'))
  const [source] = FakeSource.opened
  source?.send({ type: 'snapshot', simulation: simulation('running'), active: [] })
  expect(result.current?.simulation.status).toBe('running')
  source?.send({ type: 'finished', simulation: simulation('finished') })
  expect(result.current?.simulation.status).toBe('finished')
  expect(source?.readyState).toBe(FakeSource.CLOSED)
  expect(FakeSource.opened).toHaveLength(1)
})

it('opens the stream again after the server refused it', () => {
  const { result } = follow(simulation('running'))
  FakeSource.opened[0]?.refuse()
  act(() => vi.advanceTimersByTime(3000))
  expect(FakeSource.opened).toHaveLength(2)
  FakeSource.opened[1]?.send({ type: 'finished', simulation: simulation('finished') })
  expect(result.current?.simulation.status).toBe('finished')
})

it('stops trying when the page is left', () => {
  const { unmount } = follow(simulation('running'))
  FakeSource.opened[0]?.refuse()
  unmount()
  vi.advanceTimersByTime(10_000)
  expect(FakeSource.opened).toHaveLength(1)
})
