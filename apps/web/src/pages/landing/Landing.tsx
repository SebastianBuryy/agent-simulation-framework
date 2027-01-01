import { useEffect, useLayoutEffect, useRef } from 'react'
import { Architecture } from './Architecture'
import { Conversation } from './Conversation'
import { Cost } from './Cost'
import { Evidence } from './Evidence'
import { Footer } from './Footer'
import { Hero } from './Hero'
import { Loop } from './Loop'
import { Conversations, Plan } from './Morning'
import { Navbar } from './Navbar'
import { night } from './night'
import { Results } from './Results'
import { startSky } from './sky/startSky'
import { useDirectLink } from './useDirectLink'
import { useRewind } from './useRewind'
import './landing.css'
import './sections.css'
import './evidence.css'

/** The front page of the demo: one night, from a first try to a plan for the morning. */
export function Landing() {
  const page = useRef<HTMLDivElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)

  // The type size and smooth scrolling belong to the whole document, but only on this page.
  useLayoutEffect(() => {
    document.documentElement.classList.add('is-night')
    return () => document.documentElement.classList.remove('is-night')
  }, [])
  useRewind(page)
  useDirectLink(page)
  useEffect(() => {
    if (!canvas.current || !page.current) return
    return startSky(canvas.current, page.current, night)
  }, [])

  return (
    <div className="night" ref={page}>
      <canvas ref={canvas} aria-hidden="true" />
      <Navbar />
      <main>
        <Hero />
        <Conversation />
        <Results />
        <Loop />
        <Evidence />
        <Architecture />
        <Cost />
        <Plan />
        <Conversations />
      </main>
      <Footer />
    </div>
  )
}
