import { Slider } from 'radix-ui'
import { describe, TRAITS, versions, type Ranges, type TraitName } from '../lib/traits'
import { Tip } from './Controls'
import { Portrait } from './Portrait'

/** Someone without a range for a trait never varies in it. */
const AS_USUAL = { low: 3, high: 3 }

/** A range per trait. Every conversation draws a level from inside it. */
export function TraitRanges({
  person,
  ranges,
  onChange,
}: {
  person: string
  ranges: Ranges
  onChange: (ranges: Ranges) => void
}) {
  return (
    <div className="space-y-4">
      {TRAITS.map(({ name, low, high }) => (
        <Range
          key={name}
          label={`${person}, ${low.toLowerCase()} to ${high.toLowerCase()}`}
          ends={[low, high]}
          range={ranges[name] ?? AS_USUAL}
          onChange={(range) => {
            onChange({ ...ranges, [name satisfies TraitName]: range })
          }}
        />
      ))}
    </div>
  )
}

function Range({
  label,
  ends,
  range,
  onChange,
}: {
  label: string
  ends: [string, string]
  range: { low: number; high: number }
  onChange: (range: { low: number; high: number }) => void
}) {
  const thumb =
    'block size-5 cursor-grab rounded-full border-[3px] border-ink bg-white shadow-card transition-shadow hover:shadow-[0_0_0_6px_rgb(27_29_51/0.14)] focus-visible:shadow-[0_0_0_6px_rgb(27_29_51/0.22)] focus-visible:outline-hidden active:cursor-grabbing'
  return (
    <div>
      <p className="flex justify-between text-sm" aria-hidden="true">
        <span>{ends[0]}</span>
        <span>{ends[1]}</span>
      </p>
      <Slider.Root
        value={[range.low, range.high]}
        min={1}
        max={5}
        step={1}
        onValueChange={([low = 1, high = 5]) => {
          onChange({ low, high })
        }}
        className="relative flex h-7 touch-none items-center select-none"
      >
        <Slider.Track className="relative h-1.5 grow rounded-full bg-line forced-color-adjust-none">
          <Slider.Range className="absolute h-full rounded-full bg-accent" />
        </Slider.Track>
        <Slider.Thumb aria-label={`${label}, lowest`} className={thumb} />
        <Slider.Thumb aria-label={`${label}, highest`} className={thumb} />
      </Slider.Root>
    </div>
  )
}

/** Some of the people a set of ranges can produce. */
export function Versions({ person, ranges }: { person: string; ranges: Ranges }) {
  return (
    <ul className="grid max-w-84 grid-cols-6 gap-2">
      {versions(ranges, 6).map((levels, index) => (
        <li key={index}>
          <Tip content={sentence(describe(levels) || 'nothing unusual')}>
            <span
              tabIndex={0}
              role="img"
              aria-label={`${person}, ${describe(levels) || 'as usual'}`}
              className="block rounded-[30%]"
            >
              <Portrait name={person} levels={levels} className="w-full" />
            </span>
          </Tip>
        </li>
      ))}
    </ul>
  )
}

function sentence(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1)
}
