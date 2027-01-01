import { type RefObject, useEffect } from 'react'

const MOVES = ['wheel', 'touchstart', 'keydown', 'pointerdown'] as const
const SETTLED_MS = 5000

/**
 * Keeps a page that was opened at one of its sections there. The text above changes its height
 * while the fonts arrive, which would move the section away. It ends when the reader moves.
 */
export function useDirectLink(page: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const target = document.getElementById(location.hash.slice(1))
    if (!target || !page.current) return
    const observer = new ResizeObserver(() =>
      target.scrollIntoView({ block: 'start', behavior: 'instant' }),
    )
    const stop = () => {
      observer.disconnect()
      clearTimeout(timer)
      for (const move of MOVES) removeEventListener(move, stop)
    }
    const timer = setTimeout(stop, SETTLED_MS)
    for (const move of MOVES) addEventListener(move, stop)
    observer.observe(page.current)
    return stop
  }, [page])
}
