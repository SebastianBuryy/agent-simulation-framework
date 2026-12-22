import { getRouteApi } from '@tanstack/react-router'
import { useLiveSimulation } from '../api/live'
import { Loading } from '../components/Page'
import { Live } from './Live'
import { Report } from './report/Report'

const route = getRouteApi('/simulations/$simulationId')

/** A simulation: the conversations while they happen, then what came of them. */
export function Simulation() {
  const { simulationId } = route.useParams()
  const live = useLiveSimulation(simulationId)
  if (!live) return <Loading />
  return live.simulation.status === 'running' ? (
    <Live {...live} />
  ) : (
    <Report key={simulationId} simulation={live.simulation} />
  )
}
