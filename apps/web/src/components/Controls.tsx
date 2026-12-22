import { Check, ChevronDown } from 'lucide-react'
import { Select as RadixSelect, Slider as RadixSlider, ToggleGroup, Tooltip } from 'radix-ui'
import type { ComponentProps, ReactElement, ReactNode } from 'react'

const BUTTONS = {
  primary:
    'brand-gradient text-white shadow-[0_6px_16px_-6px_rgb(67_78_202/0.7)] hover:brightness-110',
  quiet: 'border border-line-strong bg-surface hover:border-[#a9b0c9] hover:bg-sunken',
}

/** The look of a button, for links that act as one. */
export function buttonClass(kind: keyof typeof BUTTONS = 'quiet'): string {
  return `inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium whitespace-nowrap transition duration-150 active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50 ${BUTTONS[kind]}`
}

export function Button({
  kind = 'quiet',
  className = '',
  ...props
}: ComponentProps<'button'> & { kind?: keyof typeof BUTTONS }) {
  return <button type="button" {...props} className={`${buttonClass(kind)} ${className}`} />
}

export function Slider({
  label,
  value,
  min,
  max,
  onChange,
}: {
  label: string
  value: number
  min: number
  max: number
  onChange: (value: number) => void
}) {
  return (
    <RadixSlider.Root
      value={[value]}
      min={min}
      max={max}
      onValueChange={([next]) => {
        if (next !== undefined) onChange(next)
      }}
      className="relative flex h-6 w-full touch-none items-center select-none"
    >
      <RadixSlider.Track className="relative h-1.5 grow rounded-full bg-line">
        <RadixSlider.Range className="brand-gradient absolute h-full rounded-full" />
      </RadixSlider.Track>
      <RadixSlider.Thumb
        aria-label={label}
        className="block size-5 cursor-grab rounded-full border-2 border-brand bg-white shadow-card transition-shadow hover:shadow-[0_0_0_6px_rgb(79_91_213/0.14)] focus-visible:shadow-[0_0_0_6px_rgb(79_91_213/0.22)] focus-visible:outline-none active:cursor-grabbing"
      />
    </RadixSlider.Root>
  )
}

export type Option = { value: string; label: string; detail?: string; disabled?: boolean }

export function Select({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: string
  options: Option[]
  onChange: (value: string) => void
}) {
  return (
    <RadixSelect.Root value={value} onValueChange={onChange}>
      <RadixSelect.Trigger
        aria-label={label}
        className="field flex items-center justify-between gap-3 text-left"
      >
        <span className="truncate">
          <RadixSelect.Value />
        </span>
        <ChevronDown className="size-4 shrink-0 text-muted" aria-hidden="true" />
      </RadixSelect.Trigger>
      <RadixSelect.Portal>
        <RadixSelect.Content
          position="popper"
          sideOffset={6}
          className="z-50 max-h-80 w-(--radix-select-trigger-width) min-w-56 overflow-hidden rounded-xl border border-line bg-surface p-1 shadow-lift"
        >
          <RadixSelect.Viewport>
            {options.map((option) => (
              <RadixSelect.Item
                key={option.value}
                value={option.value}
                disabled={option.disabled}
                className="flex cursor-pointer items-center justify-between gap-3 rounded-lg px-3 py-2 outline-none data-[disabled]:cursor-default data-[disabled]:text-muted data-[highlighted]:bg-brand-soft"
              >
                <span className="min-w-0">
                  <RadixSelect.ItemText>{option.label}</RadixSelect.ItemText>
                  {option.detail && (
                    <span className="block text-xs text-muted">{option.detail}</span>
                  )}
                </span>
                <RadixSelect.ItemIndicator>
                  <Check className="size-4 text-brand" aria-hidden="true" />
                </RadixSelect.ItemIndicator>
              </RadixSelect.Item>
            ))}
          </RadixSelect.Viewport>
        </RadixSelect.Content>
      </RadixSelect.Portal>
    </RadixSelect.Root>
  )
}

/** Picks one of a few options that are all worth seeing at once. */
export function Segmented({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: string
  options: Option[]
  onChange: (value: string) => void
}) {
  return (
    <ToggleGroup.Root
      type="single"
      aria-label={label}
      value={value}
      onValueChange={(next) => {
        if (next) onChange(next)
      }}
      className="flex max-w-full min-w-0 gap-1 overflow-x-auto rounded-xl bg-sunken p-1"
    >
      {options.map((option) => (
        <ToggleGroup.Item
          key={option.value}
          value={option.value}
          className="rounded-lg px-3 py-1.5 text-sm font-medium whitespace-nowrap text-muted transition hover:text-ink data-[state=on]:bg-surface data-[state=on]:text-ink data-[state=on]:shadow-card"
        >
          {option.label}
        </ToggleGroup.Item>
      ))}
    </ToggleGroup.Root>
  )
}

/** Explains a chart mark on hover and on keyboard focus. */
export function Tip({ content, children }: { content: ReactNode; children: ReactElement }) {
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>{children}</Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content
          sideOffset={6}
          collisionPadding={12}
          className="z-50 max-w-72 rounded-xl bg-ink px-3 py-2 text-sm leading-snug text-white shadow-lift"
        >
          {content}
          <Tooltip.Arrow className="fill-ink" />
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  )
}
