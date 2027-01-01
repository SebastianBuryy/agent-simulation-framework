import { queryOptions } from '@tanstack/react-query'
import { IS_DEMO } from '../lib/demo'
import { client } from './generated/client.gen'
import * as sdk from './generated/sdk.gen'
import type { AskAboutScenario, DescribeScenario, Scenario } from './generated/types.gen'
import { savedFetch } from './saved'

if (IS_DEMO) client.setConfig({ fetch: savedFetch })

/** An error whose message was written for the user by the API. */
export class ApiError extends Error {}

type Result<T> = Promise<{ data?: T; error?: unknown }>

async function unwrap<T>(result: Result<T>): Promise<T> {
  const { data, error } = await result
  if (data !== undefined) return data
  const detail = (error as { detail?: unknown } | undefined)?.detail
  throw new ApiError(
    typeof detail === 'string'
      ? detail
      : 'The app is not answering. Check that it is still running.',
  )
}

/** What to rehearse: a template or one of the user's own scenarios. */
export type Source = { template_id: string } | { scenario_id: string }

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
  estimate: (source: Source, provider: string, runs: number) =>
    queryOptions({
      queryKey: ['estimate', source, provider, runs],
      queryFn: () =>
        unwrap(
          sdk.getEstimate({
            query: { ...source, provider, runs_per_strategy: runs },
          }),
        ),
      staleTime: Infinity,
    }),
  scenarios: queryOptions({
    queryKey: ['scenarios'],
    queryFn: () => unwrap(sdk.getScenarios()),
  }),
  scenario: (id: string) =>
    queryOptions({
      queryKey: ['scenarios', id],
      queryFn: () => unwrap(sdk.getScenario({ path: { scenario_id: id } })),
    }),
  simulations: queryOptions({
    queryKey: ['simulations'],
    queryFn: () => unwrap(sdk.getSimulations()),
  }),
  simulation: (id: string) =>
    queryOptions({
      queryKey: ['simulations', id],
      queryFn: () => unwrap(sdk.getSimulation({ path: { simulation_id: id } })),
      // An ended simulation only changes when conversations are added, which updates this too.
      staleTime: ({ state }) => (state.data?.status === 'running' ? 0 : Infinity),
    }),
  moreEstimate: (id: string, runs: number) =>
    queryOptions({
      queryKey: ['simulations', id, 'more', runs],
      queryFn: () =>
        unwrap(
          sdk.getMoreEstimate({
            path: { simulation_id: id },
            query: { runs_per_strategy: runs },
          }),
        ),
      retry: false,
    }),
  run: (simulationId: string, runId: string) =>
    queryOptions({
      queryKey: ['simulations', simulationId, 'runs', runId],
      queryFn: () => unwrap(sdk.getRun({ path: { simulation_id: simulationId, run_id: runId } })),
      staleTime: Infinity,
    }),
}

/** Asks for what a description leaves out. */
export const askQuestions = (body: AskAboutScenario) => unwrap(sdk.askQuestions({ body }))

export const createScenario = (body: DescribeScenario) => unwrap(sdk.createScenario({ body }))

export const saveScenario = (id: string, scenario: Scenario) =>
  unwrap(sdk.saveScenario({ path: { scenario_id: id }, body: { scenario } }))

export async function deleteScenario(id: string): Promise<void> {
  const { error } = await sdk.deleteScenario({ path: { scenario_id: id } })
  if (error) throw new ApiError('It could not be deleted. Try again.')
}

export async function deleteSimulation(id: string): Promise<void> {
  const { error } = await sdk.deleteSimulation({ path: { simulation_id: id } })
  if (error) throw new ApiError('It could not be deleted. Try again.')
}

export const startSimulation = (body: Parameters<typeof sdk.startSimulation>[0]['body']) =>
  unwrap(sdk.startSimulation({ body }))

export const runMore = (id: string, body: Parameters<typeof sdk.runMore>[0]['body']) =>
  unwrap(sdk.runMore({ path: { simulation_id: id }, body }))

export const cancelSimulation = (id: string) =>
  unwrap(sdk.cancelSimulation({ path: { simulation_id: id } }))
