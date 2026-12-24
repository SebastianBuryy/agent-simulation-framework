import { cleanup, render } from '@testing-library/react'
import { Tooltip } from 'radix-ui'
import { afterEach, expect, it, vi } from 'vitest'
import type { ActiveRun, RunSummary, SimulationDetail } from '../api/generated/types.gen'
import { Overview } from './Overview'

const drawn = vi.hoisted(() => vi.fn())
vi.mock('./Figure', () => ({ Figure: drawn }))
vi.mock('@tanstack/react-router', () => ({ Link: () => null }))
vi.mock('./Controls', () => ({ Tip: ({ children }: { children: unknown }) => { drawn(); return children } }))

afterEach(cleanup)

it('redraws only the conversation that got a message', () => {
  const simulation = {
    id: 's',
    runs_per_strategy: 4,
    runs: ['a-000', 'a-001'].map((id) => ({ id, strategy: 'A', shape: [] }) as unknown as RunSummary),
    report: { strategies: [] },
    scenario: { protagonist: { name: 'Sam' }, counterparts: [], limits: { max_turns: 8 } },
  } as unknown as SimulationDetail
  const active = (id: string, texts: string[]): ActiveRun => ({
    id,
    strategy: 'A',
    traits: {},
    turns: texts.map((text, index) => ({ index, speaker: 'Sam', text })),
  })
  const quiet = active('a-002', ['hi'])
  const onFollow = () => undefined
  const view = (runs: ActiveRun[]) => (
    <Tooltip.Provider>
      <Overview simulation={simulation} strategies={['A']} following={{ active: runs, followed: 'a-002', onFollow }} />
    </Tooltip.Provider>
  )
  const { rerender } = render(view([quiet, active('a-003', ['hi'])]))
  drawn.mockClear()
  rerender(view([quiet, active('a-003', ['hi', 'there'])]))
  expect(drawn).toHaveBeenCalledTimes(1)
})
