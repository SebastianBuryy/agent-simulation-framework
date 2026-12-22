import { useMutation } from '@tanstack/react-query'
import { getRouteApi, Link } from '@tanstack/react-router'
import { cancelSimulation } from '../api/client'
import { useLiveSimulation } from '../api/live'
import type { SimulationDetail } from '../api/generated/types.gen'
import { Lane } from '../components/Lane'
import { Masthead } from '../components/Masthead'
import { Loading } from '../components/Notice'
import { lineFor } from '../lib/scenes'
import { Findings } from './Findings'
import { Now } from './Now'

const route = getRouteApi('/simulations/$simulationId')

export function Simulation() {
  const { simulationId } = route.useParams()
  const live = useLiveSimulation(simulationId)
  const stop = useMutation({ mutationFn: cancelSimulation })
  if (!live) return <Loading />

  const { simulation, active } = live
  const isRunning = simulation.status === 'running'
  const { scenario } = simulation
  const strategies = isRunning
    ? scenario.strategies.map((strategy) => strategy.name)
    : ranked(simulation)

  return (
    <main>
      <div data-scene={simulation.template_id}>
        <Masthead>
          <Link
            to="/rehearse/$templateId"
            params={{ templateId: simulation.template_id }}
            className="quiet-link"
          >
            Rehearse again
          </Link>
        </Masthead>
        <div className="page flex flex-wrap items-end justify-between gap-x-12 gap-y-4 pt-4 pb-10">
          <h1
            className={`voice ${isRunning ? 'max-w-[26ch] text-[clamp(2.6rem,4.6vw,5rem)]' : 'max-w-[16ch] text-[clamp(2.9rem,7vw,7.5rem)]'}`}
          >
            {headline(simulation)}
          </h1>
          <p className="max-w-[34ch] text-lg leading-snug">
            {progress(simulation)}
            {isRunning && (
              <button
                type="button"
                disabled={stop.isPending}
                onClick={() => {
                  stop.mutate(simulation.id)
                }}
                className="quiet-link ml-2 font-bold"
              >
                {stop.isPending ? 'Stopping' : 'Stop here'}
              </button>
            )}
          </p>
        </div>
        <div className="page pb-16">
          {strategies.map((name) => (
            <Lane
              key={name}
              strategy={name}
              simulation={simulation}
              active={Object.values(active).filter((run) => run.strategy === name)}
            />
          ))}
          <p className="mt-8 max-w-[70ch] leading-snug">
            Each figure is one conversation, read from top to bottom. Lines to the left are{' '}
            {scenario.protagonist.name}, lines to the right are{' '}
            {scenario.counterparts.map((person) => person.name).join(' or ')}. Solid ground means
            the goal was met. Open one to read it.
          </p>
        </div>
      </div>
      {isRunning ? (
        <Now runs={Object.values(active)} protagonist={scenario.protagonist.name} />
      ) : (
        <Findings simulation={simulation} />
      )}
    </main>
  )
}

function ranked({ report, scenario }: SimulationDetail): string[] {
  const scored = report.strategies.map((strategy) => strategy.strategy)
  const rest = scenario.strategies.map((s) => s.name).filter((name) => !scored.includes(name))
  return [...scored, ...rest]
}

function headline({ status, template_id, title, successes, runs_finished }: SimulationDetail) {
  if (status === 'running') return `“${lineFor(template_id, title)}”`
  if (runs_finished === 0) return 'Stopped before any conversation ended.'
  if (successes === 0) return 'It never got there.'
  if (successes === runs_finished) return 'It worked every time.'
  return `It worked ${successes} times in ${runs_finished}.`.replace(' 1 times', ' once')
}

function progress({ status, runs_finished, runs_total, model, error }: SimulationDetail): string {
  switch (status) {
    case 'running':
      return `${runs_finished} of ${runs_total} conversations finished on ${model}.`
    case 'finished':
      return `In simulation, on ${model}. These people are made up, so treat this as practice, not a forecast.`
    case 'cancelled':
      return `You stopped this after ${runs_finished} of ${runs_total} conversations.`
    case 'interrupted':
      return `The app closed after ${runs_finished} of ${runs_total} conversations. The finished ones are kept.`
    case 'failed':
      return `This broke off: ${error ?? 'unknown error'}`
  }
}
