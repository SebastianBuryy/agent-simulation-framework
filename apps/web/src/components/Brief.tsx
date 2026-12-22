import { useEffect, useRef } from 'react'
import type { Parameter, ParamValue } from '../api/generated/types.gen'

const PLACEHOLDER = /\{\{(\w+)\}\}/

export type Values = Record<string, ParamValue>

/** Names the parameters that appear as `{{name}}` in a text. */
export function blanksIn(text: string): string[] {
  return [...text.matchAll(/\{\{(\w+)\}\}/g)].map((match) => match[1] ?? '')
}

/** A passage of the scenario whose parameters can be rewritten in place. */
export function Brief({
  text,
  parameters,
  values,
  onChange,
}: {
  text: string
  parameters: Parameter[]
  values: Values
  onChange: (name: string, value: ParamValue) => void
}) {
  const parts = text.split(PLACEHOLDER)
  /** What touches a number, such as a percent sign or full stop, must stay on its line. */
  const suffix = (index: number) =>
    parameters.some((p) => p.name === parts[index] && p.type === 'number')
      ? (/^\S*/.exec(parts[index + 1] ?? '')?.[0] ?? '')
      : ''
  return parts.map((part, index) => {
    if (index % 2 === 0) return part.slice(index > 0 ? suffix(index - 1).length : 0)
    const parameter = parameters.find((candidate) => candidate.name === part)
    if (!parameter) return part
    const shared = {
      parameter,
      value: values[part] ?? parameter.default,
      onChange: (value: ParamValue) => {
        onChange(part, value)
      },
    }
    if (parameter.type === 'number') {
      return (
        <span key={index} className="whitespace-nowrap">
          <NumberBlank {...shared} />
          {suffix(index)}
        </span>
      )
    }
    if (parameter.type === 'choice') return <ChoiceBlank key={index} {...shared} />
    return <TextBlank key={index} {...shared} />
  })
}

type BlankProps = {
  parameter: Parameter
  value: ParamValue
  onChange: (value: ParamValue) => void
}

function NumberBlank({ parameter, value, onChange }: BlankProps) {
  return (
    <input
      type="number"
      className="blank"
      aria-label={parameter.label}
      aria-invalid={!isValid(parameter, value)}
      min={parameter.min ?? undefined}
      max={parameter.max ?? undefined}
      value={value}
      style={{ width: `${Math.max(2, String(value).length) + 0.6}ch` }}
      onChange={(event) => {
        const { value: raw, valueAsNumber } = event.target
        onChange(raw === '' ? '' : valueAsNumber)
      }}
    />
  )
}

function ChoiceBlank({ parameter, value, onChange }: BlankProps) {
  return (
    <select
      className="blank"
      aria-label={parameter.label}
      value={value}
      onChange={(event) => {
        onChange(event.target.value)
      }}
    >
      {parameter.choices?.map((choice) => (
        <option key={choice}>{choice}</option>
      ))}
    </select>
  )
}

/** Editable text that wraps with the sentence around it, which an input cannot do. */
function TextBlank({ parameter, value, onChange }: BlankProps) {
  const ref = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    const element = ref.current
    if (element && element.textContent !== value) element.textContent = String(value)
  }, [value])
  return (
    <span
      ref={ref}
      role="textbox"
      tabIndex={0}
      contentEditable="plaintext-only"
      suppressContentEditableWarning
      spellCheck={false}
      className="blank"
      aria-label={parameter.label}
      aria-invalid={!isValid(parameter, value)}
      onInput={(event) => {
        onChange(event.currentTarget.textContent)
      }}
      onKeyDown={(event) => {
        if (event.key === 'Enter') event.preventDefault()
      }}
    />
  )
}

export function isValid(parameter: Parameter, value: ParamValue): boolean {
  if (parameter.type !== 'number') return String(value).trim() !== ''
  if (typeof value !== 'number' || Number.isNaN(value)) return false
  return value >= (parameter.min ?? -Infinity) && value <= (parameter.max ?? Infinity)
}
