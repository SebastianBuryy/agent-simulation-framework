import { Link } from '@tanstack/react-router'
import { Tabs } from 'radix-ui'
import { useState } from 'react'
import type { SimulationDetail } from '../../api/generated/types.gen'
import { buttonClass, Segmented } from '../../components/Controls'
import { Overview } from '../../components/Overview'
import { Banner, Page } from '../../components/Page'
import { isScored } from '../../lib/chart'
import { modelName } from '../../lib/format'
import { Characters } from './Characters'
import { Conversations } from './Conversations'
import { Distribution } from './Distribution'
import { Endings } from './Endings'
import { Moods } from './Moods'
import { Objections } from './Objections'

const EVERY = 'all'
const TABS = [
  { value: 'endings', label: 'How they ended' },
  { value: 'objections', label: 'What they pushed back on' },
  { value: 'numbers', label: 'What may have mattered' },
  { value: 'conversations', label: 'All conversations' },
]

export function Report({ simulation }: { simulation: SimulationDetail }) {
  const { report, scenario } = simulation
  const scoredNames = report.strategies.map((s) => s.strategy)
  const rest = scenario.strategies.map((s) => s.name).filter((name) => !scoredNames.includes(name))
  return (
    <Page scene={simulation.template_id}>
      <Banner
        title={headline(simulation)}
        aside={
          simulation.scenario_id ? (
            <Link
              to="/scenarios/$scenarioId"
              params={{ scenarioId: simulation.scenario_id }}
              className={buttonClass()}
            >
              Edit and run again
            </Link>
          ) : (
            !simulation.template_id.startsWith('own:') && (
              <Link
                to="/rehearse/$templateId"
                params={{ templateId: simulation.template_id }}
                className={buttonClass()}
              >
                Run again
              </Link>
            )
          )
        }
      >
        <p className="mt-5 max-w-[60ch] text-lg leading-snug font-medium">
          {report.comparison_note}
        </p>
        <p className="mt-3 max-w-[70ch] text-sm">{caveat(simulation)}</p>
      </Banner>
      {simulation.runs.length > 0 && (
        <>
          <div className="mt-6">
            <Overview simulation={simulation} strategies={[...scoredNames, ...rest]} />
          </div>
          <Explore simulation={simulation} />
        </>
      )}
    </Page>
  )
}

/** The detail behind the overview, one question at a time. */
function Explore({ simulation }: { simulation: SimulationDetail }) {
  const { report, scenario } = simulation
  const [tab, setTab] = useState('endings')
  const [strategy, setStrategy] = useState(EVERY)
  const [theme, setTheme] = useState<string>()
  const runs = simulation.runs.filter((run) => strategy === EVERY || run.strategy === strategy)
  const scored = runs.filter(isScored)
  const chosen = report.objection_themes.find((t) => t.label === theme)
  const numbers = scenario.outcomes.filter(
    (outcome) =>
      outcome.type === 'number' && report.strategies.some((s) => s.numeric[outcome.name]),
  )
  return (
    <Tabs.Root value={tab} onValueChange={setTab} className="mt-12">
      <Tabs.List
        aria-label="Results"
        className="flex gap-x-4 overflow-x-auto border-b border-line-strong"
      >
        {TABS.map(({ value, label }) => (
          <Tabs.Trigger
            key={value}
            value={value}
            className="-mb-px border-b-[3px] border-transparent px-2 pt-2 pb-3 text-lg font-semibold tracking-tight whitespace-nowrap text-muted transition-colors hover:text-ink focus-visible:rounded-t-lg focus-visible:bg-line/70 focus-visible:outline-none data-[state=active]:border-ink data-[state=active]:text-ink"
          >
            {label}
          </Tabs.Trigger>
        ))}
      </Tabs.List>
      {tab !== 'endings' && (
        <div className="mt-5">
          <Segmented
            label="Approach"
            value={strategy}
            options={[
              { value: EVERY, label: 'All approaches' },
              ...report.strategies.map((s) => ({ value: s.strategy, label: s.strategy })),
            ]}
            onChange={setStrategy}
          />
        </div>
      )}
      <Tabs.Content value="endings" className="mt-6">
        <Endings simulation={simulation} />
      </Tabs.Content>
      <Tabs.Content value="objections" className="mt-5">
        <Objections
          themes={report.objection_themes}
          runs={scored}
          onSelect={(label) => {
            setTheme(label)
            setTab('conversations')
          }}
        />
      </Tabs.Content>
      <Tabs.Content value="numbers" className="mt-5 space-y-6">
        {numbers.map((outcome) => (
          <Distribution
            key={outcome.name}
            outcome={outcome.name}
            simulation={simulation}
            runs={scored}
          />
        ))}
        <Characters simulation={simulation} runs={scored} />
        <Moods simulation={simulation} runs={scored} />
      </Tabs.Content>
      <Tabs.Content value="conversations" className="mt-5">
        <Conversations
          simulation={simulation}
          runs={chosen ? runs.filter((run) => chosen.run_ids.includes(run.id)) : runs}
          theme={theme}
          onClearTheme={() => {
            setTheme(undefined)
          }}
        />
      </Tabs.Content>
    </Tabs.Root>
  )
}

function headline({ status, successes, runs_finished: finished }: SimulationDetail): string {
  if (status === 'failed' && finished === 0) return 'This broke off'
  if (finished === 0) return 'Stopped before any conversation ended'
  if (successes === 0) return `It didn’t work in any of ${finished}`
  if (successes === finished) return 'It worked every time'
  return successes === 1 ? `It worked once in ${finished}` : `It worked ${successes} times in ${finished}`
}

function caveat(simulation: SimulationDetail): string {
  const { status, model, runs_finished: finished, runs_total: total, error } = simulation
  const early = {
    running: '',
    finished: '',
    cancelled: `You stopped this after ${finished} of ${total} conversations. `,
    interrupted: `The app closed after ${finished} of ${total} conversations. `,
    failed: `It failed after ${finished} of ${total} conversations: ${error ?? 'unknown error'}. `,
  }[status]
  return `${early}In simulation, on ${modelName(model)}. These people are made up, so treat this as practice, not a forecast.`
}
