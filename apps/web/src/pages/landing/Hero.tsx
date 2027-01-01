import { Anchor } from './Anchor'

const LINES = ['Have it a hundred', 'times tonight.', 'Once tomorrow.']

export function Hero() {
  return (
    <section className="hero" data-stage="0" data-minute="0">
      <Anchor id="top" />
      <h1>
        {LINES.map((line) => (
          <span key={line}>
            <span>{line} </span>
          </span>
        ))}
      </h1>
      <div className="hero-rest">
        <p className="lede soft">
          convosim plays your hard conversation out between simulated people who push back, open up
          or walk away. By morning you know which way in holds up, and what to say when they resist.
        </p>
        <div className="actions">
          <a className="pill main" href="#one">
            Watch one happen
          </a>
          <a className="pill quiet" href="#conversations">
            Choose your conversation
          </a>
        </div>
      </div>
      <i className="fan" data-sky="fan" />
    </section>
  )
}
