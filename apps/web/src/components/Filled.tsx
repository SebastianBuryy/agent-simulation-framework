import type { Parameter, ParamValue } from '../api/generated/types.gen'

export type Values = Record<string, ParamValue>

/** Scenario text with its `{{parameters}}` replaced by their current values. */
export function Filled({ text, values }: { text: string; values: Values }) {
  return text.split(/\{\{(\w+)\}\}/).map((part, index) =>
    index % 2 === 0 ? (
      part
    ) : (
      <mark key={index} className="rounded bg-brand-soft px-0.5 font-medium text-brand-strong">
        {String(values[part] ?? '')}
      </mark>
    ),
  )
}

export function isValid(parameter: Parameter, value: ParamValue): boolean {
  if (parameter.type !== 'number') return String(value).trim() !== ''
  if (typeof value !== 'number' || Number.isNaN(value)) return false
  return value >= (parameter.min ?? -Infinity) && value <= (parameter.max ?? Infinity)
}
