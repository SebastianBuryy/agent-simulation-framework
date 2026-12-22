import { queryOptions } from '@tanstack/react-query'
import * as sdk from './generated/sdk.gen'

/** An error whose message was written for the user by the API. */
export class ApiError extends Error {}

type Result<T> = Promise<{ data?: T; error?: unknown }>

async function unwrap<T>(result: Result<T>): Promise<T> {
  const { data, error } = await result
  if (data !== undefined) return data
  const detail = (error as { detail?: unknown } | undefined)?.detail
  throw new ApiError(
    typeof detail === 'string' ? detail : 'The app is not answering. Check that it is still running.',
  )
}

export const queries = {
  templates: queryOptions({
    queryKey: ['templates'],
    queryFn: () => unwrap(sdk.getTemplates()),
    staleTime: Infinity,
  }),
  template: (id: string) =>
    queryOptions({
      queryKey: ['templates', id],
      queryFn: () => unwrap(sdk.getTemplate({ path: { template_id: id } })),
      staleTime: Infinity,
    }),
  providers: queryOptions({
    queryKey: ['providers'],
    queryFn: () => unwrap(sdk.getProviders()),
  }),
  estimate: (templateId: string, provider: string, runs: number) =>
    queryOptions({
      queryKey: ['estimate', templateId, provider, runs],
      queryFn: () =>
        unwrap(
          sdk.getEstimate({
            query: { template_id: templateId, provider, runs_per_strategy: runs },
          }),
        ),
      staleTime: Infinity,
    }),
  simulations: queryOptions({
    queryKey: ['simulations'],
    queryFn: () => unwrap(sdk.getSimulations()),
  }),
  simulation: (id: string) =>
    queryOptions({
      queryKey: ['simulations', id],
      queryFn: () => unwrap(sdk.getSimulation({ path: { simulation_id: id } })),
    }),
  run: (simulationId: string, runId: string) =>
    queryOptions({
      queryKey: ['simulations', simulationId, 'runs', runId],
      queryFn: () =>
        unwrap(sdk.getRun({ path: { simulation_id: simulationId, run_id: runId } })),
      staleTime: Infinity,
    }),
}

export const startSimulation = (body: Parameters<typeof sdk.startSimulation>[0]['body']) =>
  unwrap(sdk.startSimulation({ body }))

export const cancelSimulation = (id: string) =>
  unwrap(sdk.cancelSimulation({ path: { simulation_id: id } }))
