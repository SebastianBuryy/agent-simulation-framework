import { Link } from '@tanstack/react-router'
import { memo, type CSSProperties, type ReactNode } from 'react'
import type { ActiveRun, RunSummary, SimulationDetail } from '../api/generated/types.gen'
import { percent, runNumber } from '../lib/format'
import { Tip } from './Controls'
import { Figure } from './Figure'
import { Card } from './Surface'
import { RESULT_NAME, resultOf } from '../lib/result'

const FEWEST_COLUMNS = 4
const MOST_COLUMNS = 12
/** With more tries than this, the figures are smaller, so that the lanes stay within reach. */
const MANY = 36

/** What an overview needs to know about conversations that are still going. */
export type Following = {
  active: ActiveRun[]
  followed: string | undefined
  onFollow: (runId: string) => void
}

/** Every conversation of a simulation as a figure, one lane per approach. */
export function Overview({
  simulation,
  strategies,
  following,
}: {
  simulation: SimulationDetail
  strategies: string[]
  following?: Following
}) {
  const { scenario } = simulation
  return (
    <Card>
      <div className="divide-y divide-line">
        {strategies.map((name) => (
          <Lane key={name} strategy={name} simulation={simulation} following={following} />
        ))}
      </div>
      <p className="mt-6 flex flex-wrap gap-x-6 gap-y-2 border-t border-line pt-5 text-sm">
        <Key fill="bg-ink">{scenario.protagonist.name} (you)</Key>
        <Key fill="bg-accent">{scenario.counterparts.map((p) => p.name).join(' and ')}</Key>
        <Key fill="navy">Goal met</Key>
        {scenario.compromise && (
          <Key fill="bg-surface ring-2 ring-ink ring-inset">A compromise you would accept</Key>
        )}
        <span className="text-muted">
          Each figure is one conversation, from top to bottom. Open one to read it.
        </span>
      </p>
    </Card>
  )
}

function Key({ fill, children }: { fill: string; children: ReactNode }) {
  const shape = fill === 'navy' ? 'size-4 rounded-[5px]' : 'h-2 w-6 rounded-full'
  return (
    <span className="flex items-center gap-2">
      <span className={`drawn ${shape} ${fill}`} aria-hidden="true" />
      {children}
    </span>
  )
}

function Lane({
  strategy,
  simulation,
  following,
}: {
  strategy: string
  simulation: SimulationDetail
  following: Following | undefined
}) {
  const { scenario, runs_per_strategy: planned } = simulation
  const runs = simulation.runs
    .filter((run) => run.strategy === strategy)
    .toSorted((a, b) => a.id.localeCompare(b.id))
  const active = following?.active.filter((run) => run.strategy === strategy) ?? []
  const waiting = following ? Math.max(0, planned - runs.length - active.length) : 0
  const odds = simulation.report.strategies.find((s) => s.strategy === strategy)
  const rows = scenario.limits.max_turns
  const protagonist = scenario.protagonist.name
  const isDense = planned > MANY
  const columns = Math.min(Math.max(planned, FEWEST_COLUMNS), isDense ? 25 : MOST_COLUMNS)
  const height = isDense ? 'h-16' : following ? 'h-24' : 'h-32'
  return (
    <section className="grid gap-x-8 gap-y-4 py-5 first:pt-0 last:pb-0 md:grid-cols-[12.5rem_1fr]">
      <div>
        <h2 className="leading-tight font-bold tracking-tight">{strategy}</h2>
        {odds && odds.runs_scored > 0 ? (
          <Odds
            successes={odds.successes}
            compromises={scenario.compromise ? odds.compromises : null}
            scored={odds.runs_scored}
            interval={odds.interval}
          />
        ) : (
          <p className="mt-2 text-sm text-muted">
            {active.length > 0
              ? 'First tries under way'
              : simulation.status === 'running'
                ? 'Nothing finished yet'
                : 'No results'}
          </p>
        )}
      </div>
      <ul
        className="isolate grid gap-2 [grid-template-columns:repeat(auto-fill,minmax(max(var(--least),var(--share)),1fr))]"
        style={
          {
            '--least': isDense ? '2rem' : '3rem',
            '--share': `calc((100% - ${columns - 1} * 0.5rem) / ${columns})`,
          } as CSSProperties
        }
      >
        {runs.map((run) => (
          <li key={run.id}>
            <Finished
              run={run}
              simulationId={simulation.id}
              protagonist={protagonist}
              rows={rows}
              height={height}
            />
          </li>
        ))}
        {active.map((run) => (
          <li key={run.id}>
            <Growing
              run={run}
              isFollowed={following?.followed === run.id}
              onFollow={following?.onFollow}
              protagonist={protagonist}
              rows={rows}
              height={height}
            />
          </li>
        ))}
        {Array.from({ length: waiting }, (_, index) => (
          <li
            key={index}
            aria-hidden="true"
            className={`flex justify-center rounded-xl border border-dashed border-line-strong/70 py-2.5 ${height}`}
          />
        ))}
      </ul>
    </section>
  )
}

/** A conversation that is still going. Drawn again only when it changes itself. */
const Growing = memo(function Growing({
  run,
  isFollowed,
  onFollow,
  protagonist,
  rows,
  height,
}: {
  run: ActiveRun
  isFollowed: boolean
  onFollow: Following['onFollow'] | undefined
  protagonist: string
  rows: number
  height: string
}) {
  return (
    <button
      type="button"
      aria-label={`Follow ${run.strategy}, try ${runNumber(run.id)}`}
      aria-pressed={isFollowed}
      onClick={() => onFollow?.(run.id)}
      className={`block w-full rounded-xl bg-tint/60 p-2.5 ring-accent transition hover:bg-tint aria-pressed:ring-2 ${height}`}
    >
      <Figure
        isLive
        turns={run.turns.map((t) => ({ speaker: t.speaker, length: t.text.length }))}
        protagonist={protagonist}
        rows={rows}
        className="size-full"
      />
    </button>
  )
})

/** There can be hundreds of these, so a message in another conversation must not redraw them. */
const Finished = memo(function Finished({
  run,
  simulationId,
  protagonist,
  rows,
  height,
}: {
  run: RunSummary
  simulationId: string
  protagonist: string
  rows: number
  height: string
}) {
  const outcome = resultOf(run)
  const isMet = outcome === 'met'
  const result = RESULT_NAME[outcome].toLowerCase()
  const name = `${run.strategy}, try ${runNumber(run.id)}`
  return (
    <Tip
      content={
        <>
          <strong>{name}</strong>, {result}
          {run.turning_line && <span className="mt-1 block">{run.turning_line.reason}</span>}
        </>
      }
    >
      <Link
        to="/simulations/$simulationId/$runId"
        params={{ simulationId, runId: run.id }}
        aria-label={`${name}, ${result}`}
        className={`drawn block rounded-xl p-2.5 transition duration-200 ease-out-soft hover:-translate-y-1 hover:shadow-lift ${isMet ? 'navy' : outcome === 'compromise' ? 'bg-surface ring-2 ring-ink ring-inset' : 'bg-sunken'} ${height}`}
      >
        <Figure
          turns={run.shape}
          protagonist={protagonist}
          rows={rows}
          isOnNavy={isMet}
          className="size-full"
        />
      </Link>
    </Tip>
  )
})

function Odds({
  successes,
  compromises,
  scored,
  interval: [low, high],
}: {
  successes: number
  /** Nothing if you did not say what you would accept. */
  compromises: number | null
  scored: number
  interval: [number, number]
}) {
  return (
    <>
      <p className="voice mt-1.5 text-4xl">
        {successes} of {scored}
      </p>
      <div className="relative mt-2 h-1.5 rounded-full bg-line" aria-hidden="true">
        <span
          className="drawn absolute inset-y-0 rounded-full bg-ink transition-[left,right] duration-700 ease-out-soft"
          style={{ left: percent(low), right: percent(1 - high) }}
        />
      </div>
      <p className="mt-1.5 text-xs text-muted">
        In simulation, likely {percent(low)} to {percent(high)}
      </p>
      {compromises !== null && (
        <p className="mt-1 text-xs text-ink">
          Plus {compromises} with a compromise you would accept
        </p>
      )}
    </>
  )
}
