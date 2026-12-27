import { useReducedMotion } from 'motion/react'
import { useEffect, useState } from 'react'

const TYPING_MS = 1100
/** Long enough to read a message, and never so long that the page seems stuck. */
const readingTime = (length: number) => Math.min(4200, 1200 + length * 11)

/** Plays messages one after another, as somebody would write and read them. */
export function usePlayback(lengths: number[], alreadyThere: number) {
  const isStill = useReducedMotion() ?? false
  const [shown, setShown] = useState(alreadyThere)
  const [isTyping, setIsTyping] = useState(false)
  const [isPaused, setIsPaused] = useState(false)
  const total = lengths.length
  const count = isStill ? total : shown
  const isDone = count >= total

  useEffect(() => {
    if (isPaused || isDone) return
    const next = setTimeout(
      () => {
        if (isTyping) setShown((before) => before + 1)
        setIsTyping(!isTyping)
      },
      isTyping ? TYPING_MS : readingTime(lengths[count - 1] ?? 0),
    )
    return () => {
      clearTimeout(next)
    }
  }, [isPaused, isDone, isTyping, count, lengths])

  return {
    shown: count,
    isTyping: isTyping && !isDone,
    isPaused,
    isDone,
    isStill,
    toggle: () => {
      setIsPaused(!isPaused)
    },
    restart: () => {
      setShown(1)
      setIsTyping(false)
      setIsPaused(false)
    },
  }
}
