import type { ReactNode } from 'react'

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
  return (
    <section
      className={`min-w-0 rounded-card border border-line bg-surface p-5 shadow-card sm:p-6 ${className}`}
    >
      {title && (
        <div className="mb-5 flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
          <div>
            <h2 className="text-lg leading-tight font-semibold tracking-tight">{title}</h2>
            {detail && <p className="mt-1 max-w-[62ch] text-sm text-muted">{detail}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

export function ResultBadge({ success, status }: { success: boolean | null; status?: string }) {
  const [text, colours] =
    success === null || (status && status !== 'completed')
      ? ['Not scored', 'bg-sunken text-muted']
      : success
        ? ['Goal met', 'bg-good-soft text-good']
        : ['Not met', 'bg-bad-soft text-bad']
  return (
    <span
      className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${colours}`}
    >
      {text}
    </span>
  )
}

export function Avatar({ name, isYou = false }: { name: string; isYou?: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={`grid size-8 shrink-0 place-items-center rounded-full text-sm font-semibold ${
        isYou ? 'brand-gradient text-white' : 'bg-[#dde1ef] text-ink'
      }`}
    >
      {name.charAt(0)}
    </span>
  )
}
