import type { RunSummary, SimulationDetail } from '../../api/generated/types.gen'
import { Tip } from '../../components/Controls'
import { Portrait } from '../../components/Portrait'
import { Card } from '../../components/Surface'
import { percent } from '../../lib/format'

/** How often the goal was met depending on the mood the other side happened to be in. */
export function Moods({ simulation, runs }: { simulation: SimulationDetail; runs: RunSummary[] }) {
  const people = simulation.scenario.counterparts.filter((person) =>
    runs.some((run) => run.moods[person.name]),
  )
  if (people.length === 0) return null
  const telling = people.filter(({ name }) => simulation.report.telling_moods.includes(name))
  if (telling.length === 0) {
    return (
      <p className="text-sm text-muted">
        {people.map(({ name }) => `${name}’s`).join(' and ')} mood made no clear difference to how
        often the goal was met.
      </p>
    )
  }
  return (
    <Card
      title="How much their mood mattered"
      detail="Each conversation starts with the other side in a random mood. This is how often the goal was met in each one."
    >
      <div className="space-y-8">
        {telling.map((person) => (
          <section key={person.name}>
            <h3 className="mb-4 flex items-center gap-3 font-medium">
              <Portrait name={person.name} />
              {person.name}
            </h3>
            <ul className="grid gap-x-10 gap-y-4 md:grid-cols-3">
              {person.moods
                .filter((mood) => mood.trim())
                .map((mood) => (
                  <Mood
                    key={mood}
                    mood={mood}
                    runs={runs.filter((run) => run.moods[person.name] === mood)}
                  />
                ))}
            </ul>
          </section>
        ))}
      </div>
    </Card>
  )
}

function Mood({ mood, runs }: { mood: string; runs: RunSummary[] }) {
  const met = runs.filter((run) => run.success).length
  const share = runs.length === 0 ? 0 : met / runs.length
  const text = `Goal met in ${met} of ${runs.length} conversations`
  return (
    <li>
      <p className="flex items-baseline justify-between gap-4 text-sm">
        <span className="first-letter:uppercase">{mood}</span>
        <span className="shrink-0 text-muted">
          {runs.length === 0 ? 'Never came up' : `${percent(share)}, ${met} of ${runs.length}`}
        </span>
      </p>
      <Tip content={text}>
        <div
          role="img"
          tabIndex={0}
          aria-label={`${mood}: ${text}`}
          className="drawn mt-2 h-2.5 rounded-full bg-line"
        >
          <div
            className="h-full rounded-full bg-ink transition-[width] duration-500 ease-out-soft"
            style={{ width: percent(share) }}
          />
        </div>
      </Tip>
    </li>
  )
}
