import { type RefObject, useEffect, useState } from 'react'
import { stepAt, through } from './sky/progress'

/** Which of its steps a pinned section has been scrolled to. */
export function useStep(section: RefObject<HTMLElement | null>, steps: number) {
  const [step, setStep] = useState(0)
  useEffect(() => {
    const update = () => {
      const box = section.current?.getBoundingClientRect()
      if (box) setStep(stepAt(through(box.top, box.height, innerHeight), steps))
    }
    update()
    addEventListener('scroll', update, { passive: true })
    addEventListener('resize', update)
    return () => {
      removeEventListener('scroll', update)
      removeEventListener('resize', update)
    }
  }, [section, steps])
  return step
}
