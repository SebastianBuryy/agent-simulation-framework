import { Link } from '@tanstack/react-router'
import { RotateCcw } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import type { SimulationDetail } from '../../api/generated/types.gen'
import { buttonClass, Segmented } from '../../components/Controls'
import { Page } from '../../components/Page'
import { isScored, mean } from '../../lib/chart'
import { percent } from '../../lib/format'
import { Conversations } from './Conversations'
import { Distribution } from './Distribution'
import { Moods } from './Moods'
import { Objections } from './Objections'
import { Outcomes } from './Outcomes'
import { SuccessRates } from './SuccessRates'

const EVERY = 'all'

export function Report({ simulation }: { simulation: SimulationDetail }) {
  const { scenario, report } = simulation
  const [strategy, setStrategy] = useState(EVERY)
  const [theme, setTheme] = useState<string>()
  const strategies = report.strategies.map((s) => s.strategy)
  const runs = simulation.runs.filter((run) => strategy === EVERY || run.strategy === strategy)
  const scored = runs.filter(isScored)
  const chosen = report.objection_themes.find((t) => t.label === theme)
  const numbers = scenario.outcomes.filter(
    (outcome) => outcome.type === 'number' && report.strategies.some((s) => s.numeric[outcome.name]),
  )

  return (
    <Page>
      <Summary simulation={simulation} />
      {simulation.runs.length > 0 && (
        <div className="mt-6 grid grid-cols-1 gap-6 xl:grid-cols-2">
          <SuccessRates
            report={report}
            selected={strategy}
            onSelect={(name) => {
              setStrategy(name === strategy ? EVERY : name)
            }}
          />
          <Outcomes simulation={simulation} />

          <div className="sticky top-0 z-10 col-span-full -mx-2 flex flex-wrap items-center gap-x-4 gap-y-2 bg-page/90 px-2 py-3 backdrop-blur max-sm:static">
            <p className="text-sm font-medium">Below, show</p>
            <Segmented
              label="Approach"
              value={strategy}
              options={[
                { value: EVERY, label: 'All approaches' },
                ...strategies.map((name) => ({ value: name, label: name })),
              ]}
              onChange={setStrategy}
            />
          </div>

          <Objections
            themes={report.objection_themes}
            runs={scored}
            selected={theme}
            onSelect={(label) => {
              setTheme(label === theme ? undefined : label)
            }}
          />
          {numbers.map((outcome) => (
            <Distribution
              key={outcome.name}
              outcome={outcome.name}
              simulation={simulation}
              runs={scored}
            />
          ))}
          <Moods simulation={simulation} runs={scored} />
          <Conversations
            simulation={simulation}
            runs={chosen ? runs.filter((run) => chosen.run_ids.includes(run.id)) : runs}
            theme={theme}
            onClearTheme={() => {
              setTheme(undefined)
            }}
          />
        </div>
      )}
    </Page>
  )
}

function Summary({ simulation }: { simulation: SimulationDetail }) {
  const { scenario, report, runs, model } = simulation
  const scored = runs.filter(isScored)
  const met = scored.filter((run) => run.success).length
  const messages = mean(runs.map((run) => run.shape.filter((t) => t.speaker !== 'system').length))
  return (
    <header className="brand-gradient relative overflow-hidden rounded-[1.25rem] p-6 text-white shadow-lift sm:p-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <h1 className="font-medium">{scenario.title}</h1>
        <Link
          to="/rehearse/$templateId"
          params={{ templateId: simulation.template_id }}
          className={buttonClass()}
          style={{ color: 'var(--color-ink)' }}
        >
          <RotateCcw className="size-4" aria-hidden="true" />
          Run again
        </Link>
      </div>
      <p className="mt-3 max-w-[26ch] text-3xl leading-tight font-semibold tracking-tight text-balance sm:text-4xl">
        {headline(simulation)}
      </p>
      <p className="mt-3 max-w-[70ch]">{report.comparison_note}</p>
      <dl className="mt-7 grid grid-cols-2 gap-x-6 gap-y-5 border-t border-white/25 pt-6 lg:grid-cols-4">
        <Stat term="Goal met" value={scored.length ? percent(met / scored.length) : 'None'}>
          {met} of {scored.length} scored
        </Stat>
        <Stat term="Conversations" value={String(simulation.runs_finished)}>
          of {simulation.runs_total} planned
        </Stat>
        <Stat term="Approaches" value={String(scenario.strategies.length)}>
          up to {simulation.runs_per_strategy} tries each
        </Stat>
        <Stat term="Average length" value={messages.toFixed(0)}>
          messages
        </Stat>
      </dl>
      <p className="mt-6 text-sm">
        In simulation, on {model}. These people are made up, so treat this as practice, not a
        forecast.
      </p>
    </header>
  )
}

function Stat({ term, value, children }: { term: string; value: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm">{term}</dt>
      <dd className="mt-1 text-3xl font-semibold tracking-tight tabular-nums">
        {value}
        <span className="mt-0.5 block text-sm font-normal tracking-normal">{children}</span>
      </dd>
    </div>
  )
}

function headline({ status, report, runs, error }: SimulationDetail): string {
  if (status === 'failed') return `This broke off: ${error ?? 'unknown error'}`
  const [best, second] = report.strategies
  if (runs.length === 0 || !best) return 'Stopped before any conversation finished'
  const early = status === 'finished' ? '' : ', but it stopped early'
  if (best.successes === 0) return `No approach got there${early}`
  if (second && second.success_rate === best.success_rate) {
    const tied = report.strategies.filter((s) => s.success_rate === best.success_rate)
    return `${tied.map((s) => s.strategy).join(' and ')} did equally well${early}`
  }
  return `${best.strategy} worked most often${early}`
}
