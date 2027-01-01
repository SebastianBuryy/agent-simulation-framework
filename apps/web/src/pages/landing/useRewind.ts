import { type RefObject, useEffect } from 'react'

/** Links that lead further than this many windows don't scroll past everything in between. */
const FAR = 2.5

/**
 * Makes links within the page feel right at any distance. Near ones scroll smoothly. On far ones
 * the content fades in at its new place, while the sky moves through the night behind it.
 */
export function useRewind(page: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const element = page.current
    if (!element) return
    const onClick = (event: MouseEvent) => {
      const link = event.target instanceof Element && event.target.closest('a[href^="#"]')
      const id = link && link.getAttribute('href')?.slice(1)
      const target = id && document.getElementById(id)
      if (!target) return
      const isFar = Math.abs(target.getBoundingClientRect().top) > innerHeight * FAR
      document.documentElement.style.scrollBehavior = isFar ? 'auto' : ''
      if (!isFar) return
      for (const part of element.querySelectorAll(':scope > main, :scope > footer')) {
        part.animate({ opacity: [0, 0, 1] }, { duration: 900, easing: 'ease-out' })
      }
    }
    element.addEventListener('click', onClick)
    return () => {
      element.removeEventListener('click', onClick)
      document.documentElement.style.scrollBehavior = ''
    }
  }, [page])
}
