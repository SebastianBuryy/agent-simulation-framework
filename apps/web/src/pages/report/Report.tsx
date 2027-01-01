import { useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { Tabs } from 'radix-ui'
import { useState } from 'react'
import { deleteSimulation, queries } from '../../api/client'
import type { SimulationDetail } from '../../api/generated/types.gen'
import { Button, buttonClass, Segmented } from '../../components/Controls'
import { DeleteButton } from '../../components/DeleteButton'
import { Overview } from '../../components/Overview'
import { Banner, Page } from '../../components/Page'
import { isScored } from '../../lib/chart'
import { IS_DEMO } from '../../lib/demo'
import { addition, caveat, guessed, headline } from '../results'
import { expectation } from '../tradeoffs'
import { Characters } from './Characters'
import { Conversations } from './Conversations'
import { Distribution } from './Distribution'
import { Endings } from './Endings'
import { GamePlan } from './GamePlan'
import { Moods } from './Moods'
import { Objections } from './Objections'
import { RunMore } from './RunMore'
import { Setbacks } from './Setbacks'
import { Tradeoffs } from './Tradeoffs'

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
  const more = IS_DEMO ? undefined : addition(simulation)
  const [isAdding, setIsAdding] = useState(false)
  return (
    <Page scene={simulation.template_id}>
      <Banner
        title={headline(simulation)}
        aside={
          <div className="flex flex-wrap gap-3">
            {more && (
              <Button
                aria-expanded={isAdding}
                onClick={() => {
                  setIsAdding(!isAdding)
                }}
              >
                Run more
              </Button>
            )}
            <Again simulation={simulation} />
            {!IS_DEMO && <Delete id={simulation.id} />}
          </div>
        }
      >
        <div className="mt-5 max-w-[60ch] space-y-2 text-lg leading-snug font-medium">
          {[expectation(simulation), report.comparison_note].filter(Boolean).map((note) => (
            <p key={note}>{note}</p>
          ))}
        </div>
        <p className="mt-3 max-w-[70ch] text-sm">{`${caveat(simulation)} ${guessed(simulation)}`}</p>
      </Banner>
      {more && isAdding && (
        <div className="mt-6">
          <RunMore simulation={simulation} {...more} />
        </div>
      )}
      {simulation.runs.length > 0 && (
        <>
          <div className="mt-6 space-y-6">
            <Tradeoffs simulation={simulation} />
            <GamePlan simulation={simulation} />
            <Overview simulation={simulation} strategies={[...scoredNames, ...rest]} />
          </div>
          <Explore simulation={simulation} />
        </>
      )}
    </Page>
  )
}

/** The way to a new simulation of the same scenario, if it still exists. */
function Again({ simulation }: { simulation: SimulationDetail }) {
  const { scenario_id: scenarioId, template_id: templateId } = simulation
  if (scenarioId) {
    return (
      <Link to="/scenarios/$scenarioId" params={{ scenarioId }} className={buttonClass()}>
        Edit and run again
      </Link>
    )
  }
  if (templateId.startsWith('own:')) return null
  return (
    <Link to="/rehearse/$templateId" params={{ templateId }} className={buttonClass()}>
      {IS_DEMO ? 'See the people and approaches' : 'Run again'}
    </Link>
  )
}

function Delete({ id }: { id: string }) {
  const client = useQueryClient()
  const navigate = useNavigate()
  return (
    <DeleteButton
      onDelete={() => deleteSimulation(id)}
      onDeleted={async () => {
        await navigate({ to: '/' })
        client.removeQueries({ queryKey: queries.simulation(id).queryKey })
      }}
    />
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
        className="flex gap-x-4 overflow-x-auto shadow-[inset_0_-1px_0_var(--color-line-strong)]"
      >
        {TABS.map(({ value, label }) => (
          <Tabs.Trigger
            key={value}
            value={value}
            className="border-b-[3px] border-transparent px-2 pt-2 pb-3 text-lg font-semibold tracking-tight whitespace-nowrap text-muted transition-colors hover:text-ink focus-visible:rounded-t-lg focus-visible:bg-line/70 focus-visible:outline-hidden data-[state=active]:border-ink data-[state=active]:text-ink forced-colors:border-[Canvas] forced-colors:data-[state=active]:border-[Highlight]"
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
              ...report.strategies.map((s) => ({
                value: s.strategy,
                label: s.strategy,
              })),
            ]}
            onChange={setStrategy}
          />
        </div>
      )}
      <Tabs.Content value="endings" className="mt-6 space-y-6">
        <Endings simulation={simulation} />
        <Setbacks simulation={simulation} />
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
