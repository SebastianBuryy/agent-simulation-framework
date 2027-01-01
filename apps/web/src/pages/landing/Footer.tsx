import { Link } from '@tanstack/react-router'
import { RotateCcw } from 'lucide-react'
import { REPOSITORY } from '../../lib/demo'
import { Gathering } from './Gathering'
import { GitHubMark } from './GitHubMark'

const COLUMNS = [
  {
    title: 'Product',
    links: [
      { name: 'Demo', href: '#one' },
      { name: 'Action Plan', href: '#plan' },
      { name: 'Conversations', href: '#conversations' },
    ],
  },
  {
    title: 'Inside',
    links: [
      { name: 'How It Works', href: '#how' },
      { name: 'The Evidence', href: '#evidence' },
      { name: 'Architecture', href: '#architecture' },
      { name: 'What It Costs', href: '#cost' },
    ],
  },
  {
    title: 'Project',
    links: [
      { name: 'GitHub', href: REPOSITORY },
      { name: 'Lessons Learned', href: `${REPOSITORY}/blob/main/docs/lessons.md` },
      { name: 'Licence', href: `${REPOSITORY}/blob/main/LICENSE` },
    ],
  },
]

export function Footer() {
  return (
    <footer data-stage="5" data-minute="522" data-free>
      <h2>It’s 08:30. You’ve had this talk before.</h2>
      <Gathering />
      <div className="actions">
        <a className="pill main" href={REPOSITORY}>
          <GitHubMark />
          Get it on GitHub
        </a>
        <a className="pill quiet" href="#conversations">
          Open a saved conversation
        </a>
        <a className="pill quiet" href="#top">
          <RotateCcw aria-hidden="true" />
          Back to 23:48
        </a>
      </div>
      <div className="foot">
        <div>
          <b>convosim</b>
          <p>
            Rehearse a hard conversation with simulated people, before you have it with a real one.
          </p>
        </div>
        {COLUMNS.map(({ title, links }) => (
          <nav key={title} aria-label={title}>
            <b>{title}</b>
            <ul>
              {links.map(({ name, href }) => (
                <li key={name}>
                  <a href={href}>{name}</a>
                </li>
              ))}
              {title === 'Project' && (
                <li>
                  <Link to="/privacy">Privacy</Link>
                </li>
              )}
            </ul>
          </nav>
        ))}
      </div>
    </footer>
  )
}
