import { useSuspenseQuery } from '@tanstack/react-query'
import { getRouteApi, Link } from '@tanstack/react-router'
import { ArrowLeft, ChevronLeft, ChevronRight, Pause, Play } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { queries } from '../api/client'
import { turnKey } from '../api/live'
import type { Run, SimulationDetail } from '../api/generated/types.gen'
import { Bubble } from '../components/Chat'
import { Button, buttonClass, Slider } from '../components/Controls'
import { Page } from '../components/Page'
import { Card, ResultBadge } from '../components/Surface'
import { runNumber, words } from '../lib/format'

const route = getRouteApi('/simulations/$simulationId/$runId')
const MS_PER_MESSAGE = 1400

export function Replay() {
  const { simulationId, runId } = route.useParams()
  const { data: simulation } = useSuspenseQuery(queries.simulation(simulationId))
  const { data: run } = useSuspenseQuery(queries.run(simulationId, runId))
  const approach = simulation.scenario.strategies.find((s) => s.name === run.strategy)
  return (
    <Page>
      <Link
        to="/simulations/$simulationId"
        params={{ simulationId }}
        className="inline-flex items-center gap-1.5 rounded text-sm font-medium text-muted hover:text-ink"
      >
        <ArrowLeft className="size-4" aria-hidden="true" />
        {simulation.title}
      </Link>
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-3">
        <h1 className="text-3xl font-semibold tracking-tight">
          {run.strategy}, try {runNumber(run.id)}
        </h1>
        <ResultBadge success={run.success} status={run.status} />
        <Neighbours run={run} simulation={simulation} />
      </div>
      <div className="mt-6 grid grid-cols-1 items-start gap-6 xl:grid-cols-[1fr_22rem]">
        <Player key={run.id} run={run} protagonist={simulation.scenario.protagonist.name} />
        <div className="space-y-6 xl:sticky xl:top-8">
          <Card title="How it ended">
            <Outcome run={run} />
          </Card>
          <Card title="The approach">
            <p className="text-sm leading-relaxed text-muted">{approach?.instructions}</p>
          </Card>
        </div>
      </div>
    </Page>
  )
}

/** The conversation, which can also be played back message by message. */
function Player({ run, protagonist }: { run: Run; protagonist: string }) {
  const total = run.turns.length
  const [shown, setShown] = useState(total)
  const [isPlaying, setIsPlaying] = useState(false)
  const end = useRef<HTMLDivElement>(null)
  const plays = isPlaying && shown < total

  useEffect(() => {
    if (!plays) return
    end.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
    const timer = setTimeout(() => {
      setShown(shown + 1)
    }, MS_PER_MESSAGE)
    return () => {
      clearTimeout(timer)
    }
  }, [plays, shown])

  return (
    <section
      aria-label="Conversation"
      className="min-w-0 rounded-card border border-line bg-surface shadow-card"
    >
      <div className="sticky top-0 z-10 flex items-center gap-4 rounded-t-card border-b border-line bg-surface/95 px-5 py-3 backdrop-blur">
        <Button
          className="w-24"
          onClick={() => {
            if (!plays && shown === total) setShown(1)
            setIsPlaying(!plays)
          }}
        >
          {plays ? (
            <Pause className="size-4 fill-current" aria-hidden="true" />
          ) : (
            <Play className="size-4 fill-current" aria-hidden="true" />
          )}
          {plays ? 'Pause' : 'Play'}
        </Button>
        <Slider
          label="Message"
          value={shown}
          min={1}
          max={Math.max(1, total)}
          onChange={(next) => {
            setIsPlaying(false)
            setShown(next)
          }}
        />
        <span className="shrink-0 text-sm text-muted tabular-nums">
          {shown} of {total}
        </span>
      </div>
      <ol className="space-y-6 overflow-x-hidden p-5 sm:p-8">
        {run.turns.slice(0, shown).map((turn) => {
          const { turning_point: turning, agreement } = run.analysis ?? {}
          const isTurning = turning?.turn_index === turn.index
          const isAccepted = agreement?.acceptance_turn === turn.index
          return (
            <Bubble
              key={turnKey(turn)}
              turn={turn}
              isYou={turn.speaker === protagonist}
              isMarked={isTurning}
              isNew={plays}
              text={
                isAccepted ? (
                  <Quoted text={turn.text} quote={agreement.acceptance_quote} />
                ) : undefined
              }
            >
              {isTurning && <Note title="This decided it" text={turning.reason} />}
              {agreement?.proposal_turn === turn.index && (
                <Note title="The offer that was accepted" text={agreement.terms} />
              )}
            </Bubble>
          )
        })}
      </ol>
      <div ref={end} className="scroll-mb-8" />
    </section>
  )
}

function Note({ title, text }: { title: string; text: string }) {
  return (
    <p className="mt-3 rounded-xl border border-line px-4 py-3 text-left text-sm leading-relaxed">
      <strong className="block font-semibold">{title}</strong>
      <span className="text-muted">{text}</span>
    </p>
  )
}

/** Marks the words that accepted the deal, when they can be found as written. */
function Quoted({ text, quote }: { text: string; quote: string }) {
  const start = text.toLowerCase().indexOf(quote.toLowerCase())
  if (start < 0) return text
  return (
    <>
      {text.slice(0, start)}
      <mark className="rounded bg-[#ffe9b0] px-0.5 text-ink">
        {text.slice(start, start + quote.length)}
      </mark>
      {text.slice(start + quote.length)}
    </>
  )
}

function Outcome({ run }: { run: Run }) {
  const known = Object.entries(run.outcome_values).filter(([, value]) => value !== null)
  if (known.length === 0) return <p className="text-muted">{run.error ?? 'It was not scored.'}</p>
  return (
    <dl className="divide-y divide-line text-sm">
      {known.map(([name, value]) => (
        <div key={name} className="flex justify-between gap-6 py-2.5 first:pt-0 last:pb-0">
          <dt className="text-muted">{words(name)}</dt>
          <dd className="text-right font-medium">
            {typeof value === 'boolean' ? (value ? 'Yes' : 'No') : words(String(value))}
          </dd>
        </div>
      ))}
    </dl>
  )
}

function Neighbours({ run, simulation }: { run: Run; simulation: SimulationDetail }) {
  const ids = simulation.runs.map((r) => r.id).toSorted((a, b) => a.localeCompare(b))
  const position = ids.indexOf(run.id)
  const steps = [
    { id: ids[position - 1], label: 'Previous conversation', Icon: ChevronLeft },
    { id: ids[position + 1], label: 'Next conversation', Icon: ChevronRight },
  ]
  return (
    <nav aria-label="Conversations" className="ml-auto flex gap-2">
      {steps.map(
        ({ id, label, Icon }) =>
          id && (
            <Link
              key={label}
              to="/simulations/$simulationId/$runId"
              params={{ simulationId: simulation.id, runId: id }}
              aria-label={label}
              className={buttonClass()}
            >
              <Icon className="size-4" aria-hidden="true" />
            </Link>
          ),
      )}
    </nav>
  )
}
