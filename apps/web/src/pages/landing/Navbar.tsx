import { Menu, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { REPOSITORY } from '../../lib/demo'
import { GitHubMark } from './GitHubMark'

const LINKS = [
  { id: 'one', name: 'Demo' },
  { id: 'how', name: 'How It Works' },
  { id: 'architecture', name: 'Architecture' },
  { id: 'plan', name: 'Action Plan' },
  { id: 'conversations', name: 'Conversations' },
]
/** The section that is being read, and whether the navbar is in the way. */
function useReading() {
  const [current, setCurrent] = useState<string>()
  const [isHidden, setHidden] = useState(false)
  useEffect(() => {
    let last = scrollY
    const topOf = (id: string) => document.getElementById(id)?.getBoundingClientRect().top ?? 0
    // Sections that scroll freely would pass under the navbar while they are read.
    const free = [...document.querySelectorAll('[data-free]')]
    const isFree = () =>
      free.some((section) => {
        const { top, bottom } = section.getBoundingClientRect()
        return top < innerHeight && bottom > innerHeight / 2
      })
    const update = () => {
      setCurrent(LINKS.findLast(({ id }) => topOf(id) < innerHeight / 2)?.id)
      if (Math.abs(scrollY - last) < 4) return
      setHidden(scrollY > last && isFree())
      last = scrollY
    }
    update()
    addEventListener('scroll', update, { passive: true })
    return () => removeEventListener('scroll', update)
  }, [])
  return { current, isHidden }
}

export function Navbar() {
  const { current, isHidden } = useReading()
  const [isOpen, setOpen] = useState(false)
  const Icon = isOpen ? X : Menu
  return (
    <header
      className="bar"
      data-sky="bar"
      data-hidden={isHidden && !isOpen}
      onKeyDown={(event) => event.key === 'Escape' && setOpen(false)}
    >
      <a className="logo" href="#top">
        <svg viewBox="0 0 32 32" aria-hidden="true">
          <path d="M4 9h15M13 16h15M6 23h11" />
        </svg>
        convosim
      </a>
      <nav id="menu" aria-label="Main" data-open={isOpen}>
        {LINKS.map(({ id, name }) => (
          <a
            key={id}
            href={`#${id}`}
            aria-current={id === current ? 'location' : undefined}
            onClick={() => setOpen(false)}
          >
            {name}
          </a>
        ))}
        <a href={REPOSITORY} className="phone-only">
          GitHub
        </a>
      </nav>
      <div className="bar-end">
        <a href={REPOSITORY} className="github wide-only">
          <GitHubMark />
          GitHub
        </a>
        <span className="clock" data-sky="clock" aria-hidden="true">
          23:48
        </span>
        <button
          type="button"
          className="phone-only"
          aria-label="Menu"
          aria-expanded={isOpen}
          aria-controls="menu"
          onClick={() => setOpen(!isOpen)}
        >
          <Icon aria-hidden="true" />
        </button>
      </div>
    </header>
  )
}
