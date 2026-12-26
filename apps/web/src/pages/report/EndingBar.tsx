import { Tip } from '../../components/Controls'
import { percent } from '../../lib/format'
import type { Part } from '../tradeoffs'

/** With more conversations than this, blocks and gaps get too thin to tell apart. */
const MANY = 40

/** How the conversations of one approach ended, one block per conversation. */
export function EndingBar({ parts, scored }: { parts: Part[]; scored: number }) {
  const gap = scored > MANY ? 'gap-px' : 'gap-1'
  const corner = scored > MANY ? 'rounded-sm' : 'rounded-md'
  return (
    <>
      <div className={`mb-2.5 flex h-10 ${gap}`} aria-hidden="true">
        {parts.map(({ label, count, fill }) => (
          <Tip key={label} content={`${label}: ${count} of ${scored}, ${percent(count / scored)}`}>
            <span className={`group flex ${gap}`} style={{ flexGrow: count, flexBasis: 0 }}>
              {Array.from({ length: count }, (_, index) => (
                <span
                  key={index}
                  className={`drawn grow basis-0 transition group-hover:-translate-y-0.5 ${corner} ${fill}`}
                />
              ))}
            </span>
          </Tip>
        ))}
      </div>
      <p className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
        {parts.map(({ label, count, fill }) => (
          <span key={label} className="flex items-center gap-2">
            <span className={`drawn size-3 rounded-[4px] ${fill}`} aria-hidden="true" />
            {count} {label.toLowerCase()}
          </span>
        ))}
      </p>
    </>
  )
}
