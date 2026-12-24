import { QueryClient } from '@tanstack/react-query'
import { beforeEach, expect, it, vi } from 'vitest'
import { queries } from './client'
import { getSimulation } from './generated/sdk.gen'
import type { SimulationDetail } from './generated/types.gen'

vi.mock('./generated/sdk.gen')

beforeEach(() => {
  vi.mocked(getSimulation).mockReset()
})

it.each([
  ['finished', 0],
  ['running', 1],
] as const)('loads a cached %s simulation again %i times', async (status, times) => {
  const simulation = { id: 'a', status } as SimulationDetail
  vi.mocked(getSimulation).mockResolvedValue({ data: simulation } as never)
  const client = new QueryClient()
  client.setQueryData(queries.simulation('a').queryKey, simulation)
  await client.fetchQuery(queries.simulation('a'))
  expect(getSimulation).toHaveBeenCalledTimes(times)
})
