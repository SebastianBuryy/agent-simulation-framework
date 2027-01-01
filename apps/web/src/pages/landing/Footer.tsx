import { REPOSITORY } from '../../lib/demo'

const COLUMNS = [
  {
    title: 'Product',
    links: [
      { name: 'One conversation', href: '#one' },
      { name: 'The plan', href: '#plan' },
      { name: 'Conversations', href: '#conversations' },
    ],
  },
  {
    title: 'Inside',
    links: [
      { name: 'How it works', href: '#how' },
      { name: 'Architecture', href: '#architecture' },
      { name: 'What it costs', href: '#cost' },
    ],
  },
  {
    title: 'Project',
    links: [
      { name: 'GitHub', href: REPOSITORY },
      { name: 'Lessons learned', href: `${REPOSITORY}/blob/main/docs/lessons.md` },
      { name: 'Licence', href: `${REPOSITORY}/blob/main/LICENSE` },
    ],
  },
]

export function Footer() {
  return (
    <footer data-stage="5" data-minute="522">
      <h2>You’ve had this talk before.</h2>
      <div className="actions">
        <a className="pill main" href={REPOSITORY}>
          Get it on GitHub
        </a>
        <a className="pill quiet" href="#conversations">
          Open a saved conversation
        </a>
      </div>
      <div className="foot">
        <div>
          <b>convosim</b>
          <p>
            Everything here happened in simulation, between made-up people. It helps you prepare. It
            doesn’t predict what a real person will say.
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
            </ul>
          </nav>
        ))}
      </div>
    </footer>
  )
}
