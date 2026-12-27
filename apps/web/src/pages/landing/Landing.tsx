import { useSuspenseQueries, useSuspenseQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { queries } from '../../api/client'
import { buttonClass } from '../../components/Controls'
import { Page } from '../../components/Page'
import { SceneCard, sceneCardClass } from '../../components/SceneCard'
import { REPOSITORY } from '../../lib/demo'
import { byOrder } from '../../lib/lines'
import { GamePlan } from '../report/GamePlan'
import { headline } from '../results'
import { Engine } from './Engine'
import { featured } from './featured'
import { Stage } from './Stage'
import { Wall } from './Wall'

const SAMPLES = 7
const HEADING = 'voice text-[clamp(2.5rem,4.6vw,4.75rem)]'

/** The front page of the demo: one conversation, then all of them, then what they teach you. */
export function Landing() {
  const { data: simulation } = useSuspenseQuery(featured.simulation)
  const { data: run } = useSuspenseQuery(featured.conversation)
  const played = simulation.runs.length
  return (
    <Page scene={featured.template}>
      <div className="navy -mx-3 rounded-[2rem] px-6 pt-10 pb-12 sm:-mx-4 sm:px-10 lg:-mx-6 lg:px-14 lg:pt-14">
        <div className="grid items-center gap-x-16 gap-y-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <div>
            <h1 className="voice text-[clamp(3.25rem,6.3vw,7.5rem)]">
              Have the hard conversation a hundred times before you have it once
            </h1>
            <p className="mt-7 max-w-[46ch] text-lg leading-relaxed text-white/85">
              convosim plays it out between simulated people, who push back, open up or walk away.
              You see which approach holds up, and what to say when they resist.
            </p>
            <div className="mt-9 flex flex-wrap gap-3">
              <a
                href="#scenarios"
                className="inline-flex items-center rounded-xl bg-white px-5 py-3 font-medium text-ink transition duration-150 hover:bg-accent-light active:scale-[0.98]"
              >
                Choose a conversation
              </a>
              <a
                href="#how"
                className="inline-flex items-center rounded-xl border border-white/30 px-5 py-3 font-medium transition duration-150 hover:border-white hover:bg-white/10 active:scale-[0.98]"
              >
                How it works
              </a>
            </div>
          </div>
          <Stage run={run} you={simulation.scenario.protagonist.name} />
        </div>
        <div className="mt-16 border-t border-white/15 pt-12 lg:mt-20">
          <div className="mb-10 flex flex-wrap items-end justify-between gap-x-16 gap-y-5">
            <h2 className={HEADING}>That was one of {played}</h2>
            <p className="max-w-[52ch] leading-relaxed text-white/85">
              Mia lent Leo 600 pounds, and he has stopped mentioning it. She tried three ways to
              ask, {simulation.runs_per_strategy} times each, and met a different Leo every time.
              Each figure is one conversation: her messages reach left, his reach right. The bright
              ones ended the way she hoped.
            </p>
          </div>
          <Wall simulation={simulation} />
          <div className="mt-10 flex flex-wrap items-center gap-x-8 gap-y-4">
            <Link
              to="/simulations/$simulationId"
              params={{ simulationId: featured.template }}
              className="inline-flex items-center rounded-xl bg-white px-5 py-3 font-medium text-ink transition duration-150 hover:bg-accent-light active:scale-[0.98]"
            >
              Open the full report
            </Link>
            <p className="max-w-[60ch] text-sm leading-relaxed text-white/75">
              {simulation.report.comparison_note}
            </p>
          </div>
        </div>
      </div>

      <section className="pt-28">
        <div className="mb-8 flex flex-wrap items-end justify-between gap-x-16 gap-y-4">
          <h2 className={`${HEADING} max-w-[14ch]`}>You leave with a plan, in words that worked</h2>
          <p className="max-w-[48ch] text-lg leading-relaxed text-muted">
            This is the top of Mia’s report. Every step comes from conversations that went well, so
            you can see what was said and what it did.
          </p>
        </div>
        <GamePlan simulation={simulation} />
      </section>

      <Scenarios />
      <Engine run={run} />
      <RunIt />
    </Page>
  )
}

function Scenarios() {
  const { data: templates } = useSuspenseQuery(queries.templates)
  const ordered = templates.toSorted(byOrder)
  const simulations = useSuspenseQueries({
    queries: ordered.map(({ id }) => queries.simulation(id)),
  })
  return (
    <section id="scenarios" className="scroll-mt-8 pt-28">
      <h2 className={`${HEADING} mb-8`}>Which conversation are you dreading?</h2>
      <ul className="grid gap-5 lg:grid-cols-2">
        {ordered.map((template, index) => {
          const simulation = simulations[index]?.data
          if (!simulation) return null
          return (
            <li key={template.id}>
              <Link
                to="/simulations/$simulationId"
                params={{ simulationId: template.id }}
                data-scene={template.id}
                className={sceneCardClass}
              >
                <SceneCard
                  template={template}
                  samples={simulation.runs.slice(0, SAMPLES).map((run) => run.shape)}
                >
                  <span className="mt-7 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 border-t border-ink/15 pt-5">
                    <span>What worked most often</span>
                    <span className="font-semibold">{headline(simulation)}</span>
                  </span>
                </SceneCard>
              </Link>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

function RunIt() {
  return (
    <section className="scene mt-28 flex flex-wrap items-end justify-between gap-x-16 gap-y-8 rounded-[2rem] px-6 py-10 sm:px-10 lg:px-14 lg:py-14">
      <div>
        <h2 className={`${HEADING} max-w-[16ch]`}>Yours isn’t on the list?</h2>
        <p className="mt-6 max-w-[56ch] text-lg leading-relaxed">
          Describe it in a few sentences. convosim asks about what you left out, drafts the people
          and the approaches, and shows you what it had to guess. That needs a model, so it runs on
          your own computer: free with Ollama, or for a few cents with a hosted model.
        </p>
      </div>
      <a href={REPOSITORY} className={`${buttonClass('primary')} px-6 py-3.5 text-base`}>
        Get it on GitHub
      </a>
      <p className="w-full border-t border-ink/15 pt-6 text-sm">
        Everything here happened in simulation, between made-up people. It helps you prepare. It
        doesn’t predict what a real person will say.
      </p>
    </section>
  )
}
