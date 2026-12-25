import { Link } from '@tanstack/react-router'
import type { CSSProperties } from 'react'
import type { RunSummary } from '../../api/generated/types.gen'
import { Tip } from '../../components/Controls'
import { runNumber } from '../../lib/format'
import { RESULT_NAME, resultOf, type Result } from '../../lib/result'

const DOT: Record<Result, string> = {
  met: 'bg-ink',
  compromise: 'border-[3px] border-ink bg-surface',
  missed: 'bg-unmet',
  unscored: 'bg-unmet',
}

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
  const result = resultOf(run)
  const name = RESULT_NAME[result].toLowerCase()
  return (
    <Tip
      content={
        <>
          <strong>
            {run.strategy}, try {runNumber(run.id)}
          </strong>
          <br />
          {fact}, {name}. Click to read it.
        </>
      }
    >
      <Link
        to="/simulations/$simulationId/$runId"
        params={{ simulationId, runId: run.id }}
        aria-label={`${run.strategy}, try ${runNumber(run.id)}: ${fact}, ${name}`}
        className={`drawn absolute size-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-surface transition hover:z-10 hover:scale-150 focus-visible:z-10 ${DOT[result]}`}
        style={style}
      />
    </Tip>
  )
}

export function ResultLegend({ hasCompromise }: { hasCompromise: boolean }) {
  const results: Result[] = hasCompromise ? ['met', 'compromise', 'missed'] : ['met', 'missed']
  return (
    <p className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
      {results.map((result) => (
        <span key={result} className="flex items-center gap-2">
          <span className={`drawn size-3 rounded-full ${DOT[result]}`} aria-hidden="true" />
          {RESULT_NAME[result]}
        </span>
      ))}
    </p>
  )
}
