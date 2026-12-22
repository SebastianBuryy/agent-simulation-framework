import type { QueryClient } from '@tanstack/react-query'
import {
  createRootRouteWithContext,
  createRoute,
  createRouter,
  Outlet,
} from '@tanstack/react-router'
import { queries } from './api/client'
import { Loading, Notice } from './components/Notice'
import { Home } from './pages/Home'
import { Replay } from './pages/Replay'
import { Setup } from './pages/Setup'
import { Simulation } from './pages/Simulation'

const root = createRootRouteWithContext<{ client: QueryClient }>()({ component: Outlet })

const home = createRoute({
  getParentRoute: () => root,
  path: '/',
  loader: ({ context }) => context.client.ensureQueryData(queries.templates),
  component: Home,
})
const setup = createRoute({
  getParentRoute: () => root,
  path: '/rehearse/$templateId',
  loader: ({ context: { client }, params }) =>
    Promise.all([
      client.ensureQueryData(queries.template(params.templateId)),
      client.ensureQueryData(queries.providers),
    ]),
  component: Setup,
})
const simulation = createRoute({
  getParentRoute: () => root,
  path: '/simulations/$simulationId',
  loader: ({ context, params }) =>
    context.client.fetchQuery(queries.simulation(params.simulationId)),
  component: Simulation,
})
const replay = createRoute({
  getParentRoute: () => root,
  path: '/simulations/$simulationId/$runId',
  loader: ({ context: { client }, params }) =>
    Promise.all([
      client.fetchQuery(queries.simulation(params.simulationId)),
      client.ensureQueryData(queries.run(params.simulationId, params.runId)),
    ]),
  component: Replay,
})

export function makeRouter(client: QueryClient) {
  return createRouter({
    routeTree: root.addChildren([home, setup, simulation, replay]),
    context: { client },
    scrollRestoration: true,
    defaultViewTransition: true,
    defaultPendingComponent: Loading,
    defaultErrorComponent: ({ error }) => (
      <Notice
        title="That didn’t load."
        detail={error instanceof Error ? error.message : 'Something unexpected went wrong.'}
      />
    ),
    defaultNotFoundComponent: () => (
      <Notice title="Nobody here." detail="This page does not exist." />
    ),
  })
}

declare module '@tanstack/react-router' {
  interface Register {
    router: ReturnType<typeof makeRouter>
  }
}
