import type { Levels } from '../lib/traits'

const EYES = [1.1, 1.9, 2.8, 3.6, 4.3]
const SMILE = [-6, -3, 0.5, 4, 7.5]
const BROWS = [4, 2, 0, -1.4, -2.8]
const GAZE = [3.4, 1.7, 0, 0, 0]
const HAIR = [
  // Short.
  'M27 45C23 22 38 15 52 16c17 1 24 12 21 29-3-9-8-13-15-12-10 2-20 1-26 3-3 2-4 5-5 9z',
  // Long.
  'M25 66C20 34 28 15 50 15s30 19 25 51c-5 0-6-6-6-16 0-12-7-17-19-15-12-2-19 3-19 15 0 10-1 16-6 16z',
  // Parted.
  'M28 42C26 24 36 15 50 15c15 0 24 9 22 27-3-6-5-9-9-11-12 4-24 4-29 2-3 2-5 5-6 9z',
  // Swept up.
  'M28 40C24 26 30 18 38 17c4-6 18-8 26-2 8 3 11 13 8 25-2-6-5-9-10-9H38c-5 0-8 3-10 9z',
]

/**
 * A person whose face shows their character: warmth is the mouth, patience the brows,
 * openness the eyes and directness the gaze. The hair and glasses follow from the name.
 */
export function Portrait({
  name,
  levels = {},
  isYou = false,
  className = 'size-9',
}: {
  name: string
  levels?: Levels
  isYou?: boolean
  className?: string
}) {
  const { warmth = 3, patience = 3, openness = 3, directness = 3 } = levels
  const seed = hash(name)
  const gaze = pick(GAZE, directness)
  const tilt = pick(BROWS, patience)
  const eye = pick(EYES, openness)
  const smile = pick(SMILE, warmth)
  const half = 5 + directness * 0.8
  return (
    <svg
      viewBox="0 0 100 100"
      aria-hidden="true"
      className={`shrink-0 rounded-[30%] ${isYou ? 'bg-ink' : 'bg-tint'} ${className}`}
    >
      <path
        d="M10 104c0-20 16-27 40-27s40 7 40 27z"
        className={isYou ? 'fill-accent-light' : 'fill-accent'}
      />
      <rect x="42" y="62" width="16" height="20" rx="8" fill="#e9ebf3" />
      <rect x="29" y="22" width="42" height="50" rx={18 + (seed % 4)} fill="#fff" />
      <path
        d={HAIR[seed % HAIR.length]}
        className={isYou ? 'fill-accent' : 'fill-accent-strong'}
      />
      <g className="stroke-ink" strokeWidth="2.6" strokeLinecap="round" fill="none">
        <path d={`M36.5 ${41 - tilt / 2}L46 ${41 + tilt / 2}`} />
        <path d={`M63.5 ${41 - tilt / 2}L54 ${41 + tilt / 2}`} />
        <path d={`M${50 - half} 61q${half} ${smile} ${half * 2} 0`} />
        {Math.floor(seed / 7) % 3 === 0 && (
          <g strokeWidth="1.6">
            <circle cx="41" cy="49" r="7" />
            <circle cx="59" cy="49" r="7" />
            <path d="M48 49h4" />
          </g>
        )}
      </g>
      <g className="fill-ink">
        <ellipse cx={41 + gaze} cy="49" rx="2.7" ry={eye} />
        <ellipse cx={59 + gaze} cy="49" rx="2.7" ry={eye} />
      </g>
    </svg>
  )
}

function pick(values: number[], level: number): number {
  return values[level - 1] ?? 0
}

function hash(text: string): number {
  return [...text].reduce((sum, letter) => (sum * 31 + letter.charCodeAt(0)) % 9973, 7)
}
