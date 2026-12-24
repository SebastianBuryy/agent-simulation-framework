import { Link } from '@tanstack/react-router'
import type { CSSProperties } from 'react'
import type { RunSummary } from '../../api/generated/types.gen'
import { Tip } from '../../components/Controls'
import { runNumber } from '../../lib/format'

/** One conversation in a chart. Opens its replay. */
export function RunDot({
  run,
  simulationId,
  fact,
  style,
}: {
  run: RunSummary
  simulationId: string
  /** What the dot's position means, such as "Raise 12%". */
  fact: string
  style: CSSProperties
}) {
  const result = run.success ? 'goal met' : 'goal not met'
  return (
    <Tip
      content={
        <>
          <strong>
            {run.strategy}, try {runNumber(run.id)}
          </strong>
          <br />
          {fact}, {result}. Click to read it.
        </>
      }
    >
      <Link
        to="/simulations/$simulationId/$runId"
        params={{ simulationId, runId: run.id }}
        aria-label={`${run.strategy}, try ${runNumber(run.id)}: ${fact}, ${result}`}
        className={`drawn absolute size-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-surface transition hover:z-10 hover:scale-150 focus-visible:z-10 ${run.success ? 'bg-ink' : 'bg-unmet'}`}
        style={style}
      />
    </Tip>
  )
}

export function ResultLegend() {
  return (
    <p className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
      <span className="flex items-center gap-2">
        <span className="drawn size-3 rounded-full bg-ink" aria-hidden="true" />
        Goal met
      </span>
      <span className="flex items-center gap-2">
        <span className="drawn size-3 rounded-full bg-unmet" aria-hidden="true" />
        Not met
      </span>
    </p>
  )
}
