import type { Parameter, ParamValue } from '../../api/generated/types.gen'
import { Select } from '../../components/Controls'
import { isValid, type Values } from '../../components/Filled'

/** Text longer than this gets a full-width box. */
const SHORT_TEXT = 40

/** The scenario's parameters as a form. */
export function Details({
  parameters,
  values,
  onChange,
}: {
  parameters: Parameter[]
  values: Values
  onChange: (name: string, value: ParamValue) => void
}) {
  const isLong = (p: Parameter) => p.type === 'text' && String(p.default).length > SHORT_TEXT
  const ordered = [...parameters.filter((p) => !isLong(p)), ...parameters.filter(isLong)]
  return (
    <div className="grid gap-x-5 gap-y-5 sm:grid-cols-2">
      {ordered.map((parameter) => (
        <div key={parameter.name} className={isLong(parameter) ? 'col-span-full' : ''}>
          <label
            htmlFor={parameter.type === 'choice' ? undefined : parameter.name}
            className="mb-1.5 block text-sm font-medium"
          >
            {parameter.label}
          </label>
          <Field
            parameter={parameter}
            value={values[parameter.name] ?? parameter.default}
            onChange={(value) => {
              onChange(parameter.name, value)
            }}
          />
          {parameter.min !== null && parameter.max !== null && (
            <p className="mt-1.5 text-xs text-muted">
              {parameter.min.toLocaleString('en-GB')} to {parameter.max.toLocaleString('en-GB')}
            </p>
          )}
        </div>
      ))}
    </div>
  )
}

function Field({
  parameter,
  value,
  onChange,
}: {
  parameter: Parameter
  value: ParamValue
  onChange: (value: ParamValue) => void
}) {
  const invalid = !isValid(parameter, value)
  if (parameter.type === 'choice') {
    return (
      <Select
        label={parameter.label}
        value={String(value)}
        options={(parameter.choices ?? []).map((choice) => ({ value: choice, label: choice }))}
        onChange={onChange}
      />
    )
  }
  if (parameter.type === 'number') {
    return (
      <div className="relative">
        <input
          id={parameter.name}
          type="number"
          aria-invalid={invalid}
          min={parameter.min ?? undefined}
          max={parameter.max ?? undefined}
          value={value}
          onChange={({ target }) => {
            onChange(target.value === '' ? '' : target.valueAsNumber)
          }}
          className="field pr-20 tabular-nums"
        />
        {parameter.unit && (
          <span className="pointer-events-none absolute inset-y-0 right-3 flex items-center text-sm text-muted">
            {parameter.unit}
          </span>
        )}
      </div>
    )
  }
  return (
    <textarea
      id={parameter.name}
      rows={1}
      aria-invalid={invalid}
      value={String(value)}
      onChange={({ target }) => {
        onChange(target.value)
      }}
      className="field block resize-none leading-relaxed [field-sizing:content]"
    />
  )
}
