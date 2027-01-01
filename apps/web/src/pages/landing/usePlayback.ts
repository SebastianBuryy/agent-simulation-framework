import { useEffect, useState, useSyncExternalStore } from 'react'

const MS_PER_CHARACTER = 42
const SHORTEST_MS = 1600

export const readingTime = (text: string) =>
  Math.max(SHORTEST_MS, text.length * MS_PER_CHARACTER)

function watchTab(onChange: () => void) {
  document.addEventListener('visibilitychange', onChange)
  return () => document.removeEventListener('visibilitychange', onChange)
}

/**
 * Shows one line after another, for as long as each takes to read. It waits while the lines are
 * out of view or the tab is hidden. `isStill` starts at the end and doesn't play by itself.
 */
export function usePlayback(
  lines: string[],
  { isInView, isStill }: { isInView: boolean; isStill: boolean },
) {
  const last = lines.length - 1
  const [line, setLine] = useState(isStill ? last : 0)
  const [isPlaying, setPlaying] = useState(!isStill)
  const isTabVisible = useSyncExternalStore(watchTab, () => !document.hidden)
  const isOver = line === last
  const isRunning = isPlaying && isInView && isTabVisible && !isOver
  const time = readingTime(lines[line] ?? '')

  useEffect(() => {
    if (!isRunning) return
    const timer = setTimeout(() => setLine(line + 1), time)
    return () => clearTimeout(timer)
  }, [isRunning, line, time])

  return {
    line,
    isPlaying: isPlaying && !isOver,
    isOver,
    goTo: setLine,
    toggle() {
      if (isOver) setLine(0)
      setPlaying(isOver || !isPlaying)
    },
  }
}
