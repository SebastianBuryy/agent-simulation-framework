import type { ObjectionTheme, RunSummary } from '../../api/generated/types.gen'
import { Tip } from '../../components/Controls'
import { Card } from '../../components/Surface'
import { percent } from '../../lib/format'
import { ResultLegend } from './RunDot'

/** The concerns that came up, by the number of conversations they came up in. */
export function Objections({
  themes,
  runs,
  selected,
  onSelect,
}: {
  themes: ObjectionTheme[]
  runs: RunSummary[]
  selected: string | undefined
  onSelect: (label: string) => void
}) {
  const all = new Map(runs.map((run) => [run.id, run.success === true]))
  const rows = themes
    .map((theme) => ({
      ...theme,
      count: theme.run_ids.filter((id) => all.has(id)).length,
      met: theme.run_ids.filter((id) => all.get(id)).length,
    }))
    .filter((theme) => theme.count > 0)
    .toSorted((a, b) => b.count - a.count)
  const most = Math.max(1, ...rows.map((row) => row.count))
  return (
    <Card
      title="What they pushed back on"
      detail="Conversations in which each concern came up, and how many still met the goal. Click one to list them."
      action={rows.length > 0 && <ResultLegend />}
    >
      {rows.length === 0 && (
        <p className="text-muted">
          {themes.length === 0
            ? 'Objections were not grouped for this simulation. Run it again to see them.'
            : 'No objections came up here.'}
        </p>
      )}
      <ul className="space-y-1">
        {rows.map((row) => (
          <li key={row.label}>
            <Tip
              content={
                <>
                  <strong>
                    Came up in {row.count} of {runs.length}. {row.met} still met the goal.
                  </strong>
                  {row.examples.slice(0, 3).map((example) => (
                    <span key={example} className="mt-1 block">
                      {example}
                    </span>
                  ))}
                </>
              }
            >
              <button
                type="button"
                aria-pressed={selected === row.label}
                onClick={() => {
                  onSelect(row.label)
                }}
                className="-mx-3 block w-[calc(100%+1.5rem)] rounded-xl px-3 py-2 text-left transition-colors hover:bg-sunken aria-pressed:bg-brand-soft"
              >
                <span className="flex items-baseline justify-between gap-4 text-sm">
                  <span className="font-medium">{row.label}</span>
                  <span className="shrink-0 text-muted tabular-nums">
                    {row.met} of {row.count} met
                  </span>
                </span>
                <span className="mt-1.5 block h-2.5">
                  <span
                    className="flex h-full gap-0.5 overflow-hidden rounded-full transition-[width] duration-500 ease-out-soft"
                    style={{ width: percent(row.count / most) }}
                  >
                    <span className="bg-met" style={{ flexGrow: row.met }} />
                    <span className="bg-unmet" style={{ flexGrow: row.count - row.met }} />
                  </span>
                </span>
              </button>
            </Tip>
          </li>
        ))}
      </ul>
    </Card>
  )
}
