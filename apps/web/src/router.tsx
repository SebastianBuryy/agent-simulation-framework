import type { QueryClient } from '@tanstack/react-query'
import {
  createRootRouteWithContext,
  createRoute,
  createRouter,
  lazyRouteComponent,
} from '@tanstack/react-router'
import { queries } from './api/client'
import { Loading, Notice } from './components/Page'
import { Shell } from './components/Shell'
import { IS_DEMO } from './lib/demo'
import { Editor } from './pages/editor/Editor'
import { Home } from './pages/Home'
import { Privacy } from './pages/Privacy'
import { Replay } from './pages/Replay'
import { Setup } from './pages/setup/Setup'
import { Simulation } from './pages/Simulation'

const root = createRootRouteWithContext<{ client: QueryClient }>()({ component: Shell })

const home = createRoute({
  getParentRoute: () => root,
  path: '/',
  loader: ({ context: { client } }) =>
    Promise.all([
      client.ensureQueryData(queries.templates),
      client.ensureQueryData(queries.providers),
      client.fetchQuery(queries.scenarios),
      client.fetchQuery(queries.simulations),
    ]),
  component: Home,
})
const landing = createRoute({
  getParentRoute: () => root,
  path: '/',
  component: lazyRouteComponent(() => import('./pages/landing/Landing'), 'Landing'),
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
const editor = createRoute({
  getParentRoute: () => root,
  path: '/scenarios/$scenarioId',
  loader: ({ context: { client }, params }) =>
    Promise.all([
      client.ensureQueryData(queries.scenario(params.scenarioId)),
      client.ensureQueryData(queries.providers),
    ]),
  component: Editor,
})
const simulation = createRoute({
  getParentRoute: () => root,
  path: '/simulations/$simulationId',
  // A report seen before opens at once. It is loaded again behind the scenes, because deleting
  // its scenario takes away the link to it.
  loader: ({ context, params }) =>
    context.client.ensureQueryData({
      ...queries.simulation(params.simulationId),
      staleTime: 0,
      revalidateIfStale: true,
    }),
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

const privacy = createRoute({
  getParentRoute: () => root,
  path: '/privacy',
  component: Privacy,
})

export function makeRouter(client: QueryClient) {
  return createRouter({
    routeTree: root.addChildren([
      IS_DEMO ? landing : home,
      setup,
      editor,
      simulation,
      replay,
      privacy,
    ]),
    context: { client },
    basepath: import.meta.env.BASE_URL,
    scrollRestoration: true,
    defaultHashScrollIntoView: { block: 'center' },
    defaultPendingComponent: Loading,
    defaultErrorComponent: ({ error }) => (
      <Notice
        title="That didn’t load"
        detail={error instanceof Error ? error.message : 'Something unexpected went wrong.'}
      />
    ),
    defaultNotFoundComponent: () => (
      <Notice title="Page not found" detail="This page does not exist." />
    ),
  })
}

declare module '@tanstack/react-router' {
  interface Register {
    router: ReturnType<typeof makeRouter>
  }
}
