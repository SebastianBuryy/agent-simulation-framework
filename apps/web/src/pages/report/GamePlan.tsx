import { Link } from '@tanstack/react-router'
import { Check, Copy, Printer } from 'lucide-react'
import { Tabs } from 'radix-ui'
import { Fragment, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import type { SimulationDetail } from '../../api/generated/types.gen'
import { Bubble } from '../../components/Chat'
import { Button } from '../../components/Controls'
import { Card } from '../../components/Surface'
import { asText, findings, ORIGIN, speakerName, type Step, steps } from '../plan'

/** What to take into the real conversation, in the order it will be needed. */
export function GamePlan({ simulation }: { simulation: SimulationDetail }) {
  const plan = steps(simulation)
  const found = findings(simulation)
  const words = useRef<HTMLDivElement>(null)
  if (plan.length === 0) return null
  const settled = simulation.runs.some((run) => run.compromise)
  const hasWords = plan.some(({ messages }) => messages.length > 0)
  return (
    <Card
      title="Your game plan, step by step"
      detail={
        hasWords
          ? `How to open, what they may say and what to answer. Every quote is from a conversation that met the goal${settled ? ' or ended in a compromise you would accept' : ''}.`
          : 'No wording here led to the goal, so there is none to recommend. These are the objections to prepare for.'
      }
      action={<Take simulation={simulation} />}
    >
      {simulation.report.plan?.caution && (
        <p className="mb-6 rounded-xl bg-sunken px-4 py-3 text-sm">
          {simulation.report.plan.caution}
        </p>
      )}
      <Tabs.Root
        defaultValue="0"
        orientation="vertical"
        onValueChange={() => {
          // On a narrow screen the words are below the list, out of sight.
          if (matchMedia('(width < 64rem)').matches) {
            requestAnimationFrame(() => words.current?.scrollIntoView({ block: 'start' }))
          }
        }}
        className="grid gap-x-8 gap-y-6 lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)]"
      >
        <Tabs.List aria-label="Game plan" className="flex flex-col gap-1">
          {plan.map(({ title, summary }, index) => (
            <Tabs.Trigger
              key={title}
              value={String(index)}
              className="flex gap-3 rounded-xl px-4 py-3 text-left transition-colors hover:bg-sunken data-[state=active]:bg-tint forced-colors:data-[state=active]:outline-1"
            >
              <span className="w-5 shrink-0 leading-snug font-semibold text-muted">
                {index + 1}
              </span>
              <span className="min-w-0">
                <span className="block leading-snug font-semibold">{title}</span>
                <span className="mt-0.5 line-clamp-3 text-sm text-ink/75">{summary}</span>
              </span>
            </Tabs.Trigger>
          ))}
        </Tabs.List>
        <div ref={words} className="min-w-0 scroll-mt-4">
          {plan.map((step, index) => (
            <Tabs.Content key={step.title} value={String(index)} className="min-w-0 rounded-xl">
              <Words step={step} simulation={simulation} />
            </Tabs.Content>
          ))}
        </div>
      </Tabs.Root>
      {found.length > 0 && (
        <ul className="mt-6 space-y-2 border-t border-line pt-5 text-sm">
          {found.map((finding) => (
            <li key={finding}>{finding}</li>
          ))}
        </ul>
      )}
      <Sheet simulation={simulation} />
    </Card>
  )
}

function Words({ step, simulation }: { step: Step; simulation: SimulationDetail }) {
  const { note, messages, isChoice } = step
  const you = simulation.scenario.protagonist.name
  const sources = [...new Map(messages.map((message) => [message.run_id, message])).values()]
  return (
    <>
      {note && <p className="mb-5 text-sm text-muted">{note}</p>}
      <ol className="space-y-5">
        {messages.map(({ run_id: run, turn_index: index, speaker, text }, position) => (
          <Fragment key={`${run} ${index}`}>
            {isChoice && position > 0 && <li className="text-center text-sm text-muted">or</li>}
            <Bubble
              turn={{ index, speaker, text }}
              isYou={speaker === you}
              levels={simulation.runs.find(({ id }) => id === run)?.traits[speaker]}
              isNew={false}
            />
          </Fragment>
        ))}
      </ol>
      <p className="mt-5 flex flex-wrap gap-x-6 gap-y-2 text-sm font-medium">
        {sources.map(({ run_id: runId, turn_index: index }, position) => (
          <Link
            key={runId}
            to="/simulations/$simulationId/$runId"
            params={{ simulationId: simulation.id, runId }}
            hash={`message-${index}`}
            className="rounded underline decoration-line-strong underline-offset-4 hover:decoration-ink"
          >
            {sources.length === 1
              ? 'Read the whole conversation'
              : `Read conversation ${position + 1}`}
          </Link>
        ))}
      </p>
    </>
  )
}

/** The ways to have the plan at hand when the page is not. */
function Take({ simulation }: { simulation: SimulationDetail }) {
  const [copied, setCopied] = useState<boolean>()
  useEffect(() => {
    if (copied === undefined) return
    const timer = setTimeout(() => {
      setCopied(undefined)
    }, 2000)
    return () => {
      clearTimeout(timer)
    }
  }, [copied])
  async function copy() {
    try {
      await navigator.clipboard.writeText(asText(simulation))
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }
  return (
    <div className="flex flex-wrap gap-2">
      <Button onClick={() => void copy()}>
        {copied ? (
          <Check className="size-4" aria-hidden="true" />
        ) : (
          <Copy className="size-4" aria-hidden="true" />
        )}
        <span aria-live="polite">
          {copied === undefined ? 'Copy' : copied ? 'Copied' : 'Could not copy'}
        </span>
      </Button>
      <Button
        onClick={() => {
          window.print()
        }}
      >
        <Printer className="size-4" aria-hidden="true" />
        Print
      </Button>
    </div>
  )
}

/** The plan on paper. It takes the place of the whole page when printing. */
function Sheet({ simulation }: { simulation: SimulationDetail }) {
  return createPortal(
    <div className="sheet hidden text-xs leading-snug">
      <p className="mb-4 text-xl font-bold">{simulation.title}: game plan</p>
      {simulation.report.plan?.caution && <p className="mb-4">{simulation.report.plan.caution}</p>}
      {steps(simulation).map(({ title, summary, messages, isChoice }, index) => (
        <div key={title} className="mb-3 break-inside-avoid">
          <p className="mb-1 text-sm">
            <strong>
              {index + 1}. {title}.
            </strong>{' '}
            {summary}
          </p>
          {messages.map(({ run_id: run, turn_index: index, speaker, text }, position) => (
            <p key={`${run} ${index}`} className="pl-4">
              {isChoice && position > 0 && 'or '}
              <strong>{speakerName(speaker, simulation)}:</strong> {text}
            </p>
          ))}
        </div>
      ))}
      {findings(simulation).map((finding) => (
        <p key={finding}>{finding}</p>
      ))}
      <p className="mt-4 text-muted">{ORIGIN}</p>
    </div>,
    document.body,
  )
}
