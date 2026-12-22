import { useSuspenseQuery } from '@tanstack/react-query'
import { getRouteApi, Link } from '@tanstack/react-router'
import { queries } from '../api/client'
import type { Run, SimulationDetail, Turn } from '../api/generated/types.gen'
import { Masthead } from '../components/Masthead'
import { Shape } from '../components/Shape'
import { runNumber, words } from '../lib/format'

const route = getRouteApi('/simulations/$simulationId/$runId')

export function Replay() {
  const { simulationId, runId } = route.useParams()
  const { data: simulation } = useSuspenseQuery(queries.simulation(simulationId))
  const { data: run } = useSuspenseQuery(queries.run(simulationId, runId))
  const { scenario } = simulation
  const protagonist = scenario.protagonist.name
  const shape = run.turns.map((turn) => ({ speaker: turn.speaker, length: turn.text.length }))

  return (
    <div className="grid min-h-svh lg:grid-cols-[minmax(20rem,30vw)_1fr]">
      <aside
        data-scene={simulation.template_id}
        className="flex flex-col lg:sticky lg:top-0 lg:h-svh"
      >
        <Masthead />
        <div className="page flex grow flex-col gap-6 overflow-hidden pb-8">
          <h1 className="voice text-5xl lg:text-[clamp(2.8rem,4.6vw,5rem)]">{verdict(run)}</h1>
          <p className="text-lg leading-snug">
            {run.strategy}, try {runNumber(run.id)}.{' '}
            {scenario.strategies.find((s) => s.name === run.strategy)?.instructions}
          </p>
          <Shape
            turns={shape}
            protagonist={protagonist}
            className="hidden min-h-0 w-full grow lg:block"
          />
          <Link
            to="/simulations/$simulationId"
            params={{ simulationId }}
            className="quiet-link w-fit font-semibold"
          >
            All {simulation.runs_finished} conversations
          </Link>
        </div>
      </aside>
      <main data-scene={simulation.template_id} className="page bg-white! py-12 text-[#1c1838]! lg:py-20">
        <ol className="space-y-9">
          {run.turns.map((turn, position) => (
            <Line key={position} turn={turn} run={run} protagonist={protagonist} />
          ))}
        </ol>
        <Outcome run={run} />
        <Neighbours run={run} simulation={simulation} />
      </main>
    </div>
  )
}

function verdict(run: Run): string {
  if (run.status !== 'completed') return 'This one broke off.'
  return run.success ? 'This one worked.' : 'This one didn’t get there.'
}

function Line({ turn, run, protagonist }: { turn: Turn; run: Run; protagonist: string }) {
  if (turn.speaker === 'system') {
    return <li className="py-3 text-center font-semibold">{turn.text}</li>
  }
  const { turning_point: turning, agreement } = run.analysis ?? {}
  const isYou = turn.speaker === protagonist
  const isTurning = turning?.turn_index === turn.index
  return (
    <li className={isYou ? 'max-w-[56ch]' : 'ml-auto max-w-[56ch] lg:mr-[4%]'}>
      <p className={`text-xl leading-relaxed ${isYou ? 'font-medium' : ''}`}>
        <strong className={`block text-base ${isYou ? '' : 'text-[#a3291c]'}`}>
          {turn.speaker}
        </strong>
        {agreement?.acceptance_turn === turn.index ? (
          <Quoted text={turn.text} quote={agreement.acceptance_quote} />
        ) : (
          turn.text
        )}
      </p>
      {agreement?.proposal_turn === turn.index && (
        <Note title="The offer that was accepted" text={agreement.terms} />
      )}
      {isTurning && <Note title="The turning point" text={turning.reason} />}
    </li>
  )
}

function Note({ title, text }: { title: string; text: string }) {
  return (
    <p className="mt-4 bg-ground px-5 py-4 text-lg leading-snug text-ink">
      <strong className="block">{title}</strong>
      {text}
    </p>
  )
}

/** Marks the words that accepted the deal, when they can be found as written. */
function Quoted({ text, quote }: { text: string; quote: string }) {
  const start = text.toLowerCase().indexOf(quote.toLowerCase())
  if (start < 0) return <mark className="bg-ground text-ink">{text}</mark>
  return (
    <>
      {text.slice(0, start)}
      <mark className="bg-ground text-ink">{text.slice(start, start + quote.length)}</mark>
      {text.slice(start + quote.length)}
    </>
  )
}

function Outcome({ run }: { run: Run }) {
  const known = Object.entries(run.outcome_values).filter(([, value]) => value !== null)
  if (known.length === 0) return <p className="mt-20 text-xl">{run.error}</p>
  return (
    <section className="mt-24">
      <h2 className="voice text-5xl">Where it ended</h2>
      <dl className="mt-8 grid max-w-2xl grid-cols-[auto_1fr] gap-x-10 gap-y-3 text-xl">
        {known.map(([name, value]) => (
          <div key={name} className="contents">
            <dt>{words(name)}</dt>
            <dd className="font-bold">
              {typeof value === 'boolean' ? (value ? 'Yes' : 'No') : words(String(value))}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

function Neighbours({ run, simulation }: { run: Run; simulation: SimulationDetail }) {
  const ids = simulation.runs.map((other) => other.id).toSorted()
  const at = ids.indexOf(run.id)
  const link = (id: string | undefined, label: string) =>
    id && (
      <Link
        to="/simulations/$simulationId/$runId"
        params={{ simulationId: simulation.id, runId: id }}
        className="quiet-link text-xl font-semibold"
      >
        {label}
      </Link>
    )
  return (
    <nav className="mt-20 flex justify-between gap-8" aria-label="Other conversations">
      {link(ids[at - 1], 'Previous conversation') || <span />}
      {link(ids[at + 1], 'Next conversation')}
    </nav>
  )
}
