import { type ReactNode, useId } from 'react'
import { RESULT_NAME, type Result } from '../lib/result'

/** A titled panel. Every block of content in the app sits on one of these. */
export function Card({
  title,
  detail,
  action,
  className = '',
  children,
}: {
  title?: ReactNode
  detail?: ReactNode
  action?: ReactNode
  className?: string
  children: ReactNode
}) {
  const heading = useId()
  return (
    <section
      aria-labelledby={title ? heading : undefined}
      className={`min-w-0 rounded-card border border-line bg-surface p-5 shadow-card sm:p-6 ${className}`}
    >
      {title && (
        <div className="mb-5 flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
          <div>
            <h2 id={heading} className="text-xl leading-tight font-bold tracking-tight">{title}</h2>
            {detail && <p className="mt-1 max-w-[62ch] text-sm text-muted">{detail}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

const BADGE: Record<Result, string> = {
  met: 'bg-good-soft text-good',
  compromise: 'bg-surface text-ink ring-1 ring-ink ring-inset',
  missed: 'bg-bad-soft text-bad',
  unscored: 'bg-sunken text-muted',
}

export function ResultBadge({ result }: { result: Result }) {
  return (
    <span
      className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${BADGE[result]}`}
    >
      {RESULT_NAME[result]}
    </span>
  )
}
