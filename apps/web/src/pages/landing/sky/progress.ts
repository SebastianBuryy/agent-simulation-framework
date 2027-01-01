import { clamp, smooth } from './numbers'

/** A section of the page: where its top is in the window, and what the sky does there. */
export type Stop = { top: number; stage: number; minute: number }

/** Blends from one section to the next while the next one moves into the window. */
export function progressOf(stops: Stop[], view: number) {
  let stage = stops[0]?.stage ?? 0
  let minute = stops[0]?.minute ?? 0
  stops.slice(1).forEach((stop, i) => {
    const before = stops[i] ?? stop
    const arrived = clamp(1 - stop.top / (view * 0.95))
    stage += (stop.stage - before.stage) * arrived
    minute += (stop.minute - before.minute) * smooth(arrived)
  })
  return { stage, minute }
}

/** How much of a pinned section has been scrolled through, from 0 to 1. */
export const through = (top: number, height: number, view: number) =>
  clamp(-top / Math.max(1, height - view))

/** Which of several equal parts that is. */
export const stepAt = (progress: number, steps: number) =>
  clamp(Math.floor(progress * steps), 0, steps - 1)
