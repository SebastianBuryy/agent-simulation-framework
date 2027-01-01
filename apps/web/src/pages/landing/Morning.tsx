import { Link } from '@tanstack/react-router'
import { REPOSITORY } from '../../lib/demo'
import { Anchor } from './Anchor'
import { night } from './night'

const TOTAL = night.runs.length
const [BEST] = night.approaches

const TURNS = [
  {
    title: 'Open like this',
    quote: night.plan.opening,
    why: `${BEST?.name} met the goal in ${BEST?.met} of ${BEST?.of} in simulation. The lead is too small to be sure of, and the report says so.`,
  },
  {
    title: 'When he is afraid to promise',
    quote: night.plan.promises,
    why: `This fear came up in ${night.worries.promises} of ${TOTAL} conversations, so expect it.`,
  },
  {
    title: 'When money is tight',
    quote: night.plan.money,
    why: 'He answered with 150 a month, until all 600 were back.',
  },
]

export function Plan() {
  return (
    <section className="dawn" data-stage="5" data-minute="412">
      <Anchor id="plan" />
      <h2>By morning you know what to say</h2>
      <p className="lede soft">
        Every line in your plan was said in a conversation that went well.
      </p>
      <div className="horizon" data-sky="horizon" />
      <ol className="turns">
        {TURNS.map(({ title, quote, why }) => (
          <li key={title}>
            <h3>{title}</h3>
            <p className="quote">“{quote}”</p>
            <p className="why">{why}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}

export function Conversations() {
  return (
    <section className="yours" data-stage="5" data-minute="455">
      <Anchor id="conversations" />
      <h2>Which one are you dreading?</h2>
      <ul className="rows">
        {night.scenarios.map(({ id, line, best }) => (
          <li key={id}>
            <Link to="/simulations/$simulationId" params={{ simulationId: id }}>
              <strong>“{line}”</strong>
              <span className="soft">
                <b>{best.name}</b> met the goal in {best.met} of {best.of} in simulation
              </span>
            </Link>
          </li>
        ))}
      </ul>
      <p className="lede soft">
        Yours isn’t on the list? Describe it in a few sentences, and convosim builds the people and
        the approaches. That part runs on your own computer, so{' '}
        <a className="text-link" href={REPOSITORY}>
          get it on GitHub
        </a>
        .
      </p>
    </section>
  )
}
