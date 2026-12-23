import { useId } from 'react'
import type { Hint } from '../../api/generated/types.gen'

/** A labelled text box that grows with its text. Hints about it are shown underneath. */
export function TextField({
  label,
  value,
  rows = 1,
  hints = [],
  isLabelHidden = false,
  className = '',
  onChange,
}: {
  label: string
  value: string
  rows?: number
  hints?: Hint[]
  isLabelHidden?: boolean
  className?: string
  onChange: (value: string) => void
}) {
  const id = useId()
  return (
    <div>
      <label
        htmlFor={id}
        className={isLabelHidden ? 'sr-only' : 'mb-1.5 block text-sm font-medium'}
      >
        {label}
      </label>
      <textarea
        id={id}
        rows={rows}
        value={value}
        aria-describedby={hints.length > 0 ? `${id}-hints` : undefined}
        onChange={(event) => {
          onChange(event.target.value)
        }}
        className={`field block resize-none [field-sizing:content] ${className}`}
      />
      <Hints id={`${id}-hints`} hints={hints} />
    </div>
  )
}

export function Hints({ id, hints }: { id?: string; hints: Hint[] }) {
  if (hints.length === 0) return null
  return (
    <ul id={id} className="mt-2 space-y-1 text-sm">
      {hints.map(({ message }) => (
        <li key={message} className="rounded-lg bg-[#fff3d6] px-3 py-2 leading-snug">
          {message}
        </li>
      ))}
    </ul>
  )
}
