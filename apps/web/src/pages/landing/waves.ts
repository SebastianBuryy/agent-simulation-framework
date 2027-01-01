import type { NightRun } from './night'

/** One bar of a sound wave: how loud it is, from 0 to 1, and whether its conversation went well. */
export type Bar = { height: number; isMet: boolean }

const SECONDS_PER_BAR = 4
/** A message this long reaches the full height. */
const LOUDEST = 420
const QUIETEST = 0.12

/** All conversations one after another, as a recording. Longer messages are louder. */
export function recording(runs: NightRun[]): Bar[] {
  return runs.flatMap(({ swings, seconds, ending }) => {
    const bars = Math.max(1, Math.round(seconds / SECONDS_PER_BAR))
    return Array.from({ length: bars }, (_, i) => {
      const length = Math.abs(swings[Math.floor((i / bars) * swings.length)] ?? 0)
      return {
        height: Math.min(1, Math.max(QUIETEST, length / LOUDEST)),
        isMet: ending === 'full_plan',
      }
    })
  })
}

/** The same recording, cut into lanes of equal length. */
export function lanesOf(bars: Bar[], lanes: number): Bar[][] {
  const length = Math.ceil(bars.length / lanes)
  return Array.from({ length: lanes }, (_, i) => bars.slice(i * length, (i + 1) * length))
}
