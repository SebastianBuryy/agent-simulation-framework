import { clamp, mix } from './numbers'

export type Rgb = [number, number, number]
export type Sky = { top: Rgb; middle: Rgb; bottom: Rgb; stars: number }

const START = 23 * 60 + 48
const WHITE: Rgb = [1, 1, 1]
const INK: Rgb = [34 / 255, 24 / 255, 58 / 255]
/** From here on the sky is light enough for dark text. */
const DAYBREAK = 362

const rgb = (hex: string) =>
  [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255) as Rgb

/** The sky at some minutes after 23:48. It blends from one to the next. */
const HOURS: (Sky & { minute: number })[] = (
  [
    [0, '#070c2b', '#111c57', '#26338a', 1],
    [132, '#070b2a', '#0f1a55', '#1c2a78', 1],
    [262, '#0a1138', '#1b2668', '#3b3f94', 0.8],
    [318, '#16205a', '#353c8c', '#6b5aa0', 0.35],
    [342, '#24357c', '#55509c', '#7f5f9e', 0.15],
    [385, '#7d9fdc', '#e0b3c0', '#ffbd96', 0],
    [412, '#8fb8ea', '#fbd0b8', '#ffd9b0', 0],
    [455, '#bfdcf8', '#fdebdc', '#ffefdb', 0],
    [522, '#a9d0f7', '#dcedfb', '#fff3e0', 0],
  ] as const
).map(([minute, top, middle, bottom, stars]) => ({
  minute,
  top: rgb(top),
  middle: rgb(middle),
  bottom: rgb(bottom),
  stars,
}))

export function skyAt(minute: number): Sky {
  const next = clamp(
    HOURS.findIndex((hour) => hour.minute > minute),
    1,
    HOURS.length - 1,
  )
  const isOver = minute >= (HOURS.at(-1)?.minute ?? 0)
  const b = HOURS[isOver ? HOURS.length - 1 : next]
  const a = HOURS[isOver ? HOURS.length - 2 : next - 1]
  if (!a || !b) throw new Error('The night needs at least two hours')
  const t = clamp((minute - a.minute) / (b.minute - a.minute))
  const blend = (from: Rgb, to: Rgb) => from.map((x, i) => mix(x, to[i] ?? x, t)) as Rgb
  return {
    top: blend(a.top, b.top),
    middle: blend(a.middle, b.middle),
    bottom: blend(a.bottom, b.bottom),
    stars: mix(a.stars, b.stars, t),
  }
}

export const isDay = (minute: number) => minute >= DAYBREAK
export const inkAt = (minute: number) => (isDay(minute) ? INK : WHITE)

export function clockAt(minute: number) {
  const now = Math.floor(START + minute)
  const two = (n: number) => String(n).padStart(2, '0')
  return `${two(Math.floor(now / 60) % 24)}:${two(now % 60)}`
}

export const css = (colour: Rgb) => colour.map((x) => Math.round(x * 255)).join(' ')
