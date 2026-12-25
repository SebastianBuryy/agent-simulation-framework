import { Link } from '@tanstack/react-router'
import { ChevronRight, X } from 'lucide-react'
import { useState } from 'react'
import type { RunSummary, SimulationDetail } from '../../api/generated/types.gen'
import { Button, Segmented } from '../../components/Controls'
import { Card, ResultBadge } from '../../components/Surface'
import { runNumber } from '../../lib/format'
import { RESULT_NAME, resultOf } from '../../lib/result'

const FIRST = 6

const option = (value: 'met' | 'compromise' | 'missed') => ({ value, label: RESULT_NAME[value] })

/** Every conversation behind the charts, with the line that decided it. */
export function Conversations({
  simulation,
  runs,
  theme,
  onClearTheme,
}: {
  simulation: SimulationDetail
  runs: RunSummary[]
  theme: string | undefined
  onClearTheme: () => void
}) {
  const [result, setResult] = useState('all')
  const [showsAll, setShowsAll] = useState(false)
  const matching = runs
    .filter((run) => result === 'all' || resultOf(run) === result)
    .toSorted((a, b) => a.id.localeCompare(b.id))
  const options = [
    { value: 'all', label: 'All' },
    option('met'),
    ...(simulation.scenario.compromise ? [option('compromise')] : []),
    option('missed'),
  ]
  const visible = showsAll ? matching : matching.slice(0, FIRST)
  return (
    <Card
      title={`Conversations (${matching.length})`}
      detail="Each with the message that decided it."
      action={
        <div className="flex flex-wrap items-center gap-3">
          {theme && (
            <Button onClick={onClearTheme}>
              {theme}
              <X className="size-4" aria-label="Clear" />
            </Button>
          )}
          <Segmented label="Result" value={result} options={options} onChange={setResult} />
        </div>
      }
    >
      {matching.length === 0 && <p className="text-muted">No conversations match.</p>}
      <ul className="-mx-3 divide-y divide-line">
        {visible.map((run) => (
          <li key={run.id}>
            <Link
              to="/simulations/$simulationId/$runId"
              params={{ simulationId: simulation.id, runId: run.id }}
              className="group grid grid-cols-[1fr_auto] items-center gap-x-6 gap-y-2 rounded-xl px-3 py-4 transition-colors hover:bg-sunken lg:grid-cols-[13rem_6rem_1fr_auto]"
            >
              <span className="font-medium">
                {run.strategy}
                <span className="block text-sm font-normal text-muted">Try {runNumber(run.id)}</span>
              </span>
              <span>
                <ResultBadge result={resultOf(run)} />
              </span>
              <span className="text-sm leading-relaxed max-lg:col-span-full">
                {run.turning_line ? (
                  <>
                    <span className="line-clamp-2">
                      <strong className="font-semibold">{run.turning_line.speaker}:</strong>{' '}
                      {run.turning_line.text}
                    </span>
                    <span className="mt-0.5 line-clamp-1 text-muted">{run.turning_line.reason}</span>
                  </>
                ) : (
                  <span className="text-muted">{run.error ?? 'No single message decided it.'}</span>
                )}
              </span>
              <ChevronRight
                className="size-5 text-line-strong transition group-hover:translate-x-0.5 group-hover:text-ink max-lg:hidden"
                aria-hidden="true"
              />
            </Link>
          </li>
        ))}
      </ul>
      {matching.length > FIRST && (
        <Button
          className="mt-4"
          onClick={() => {
            setShowsAll(!showsAll)
          }}
        >
          {showsAll ? 'Show fewer' : `Show all ${matching.length}`}
        </Button>
      )}
    </Card>
  )
}
