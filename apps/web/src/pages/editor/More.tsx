import { useState } from 'react'
import type { Persona, Scenario } from '../../api/generated/types.gen'
import { Slider } from '../../components/Controls'
import { words } from '../../lib/format'
import { TextField } from './fields'

const FEWEST_MESSAGES = 6
const MOST_MESSAGES = 30

/** What most people never need to change. */
export function More({
  scenario,
  onChange,
  onPersonChange,
}: {
  scenario: Scenario
  onChange: (part: Partial<Scenario>) => void
  onPersonChange: (index: number, person: Persona) => void
}) {
  const { counterparts, outcomes, limits } = scenario
  return (
    <details className="group rounded-card border border-line bg-surface p-6 shadow-card">
      <summary className="w-fit cursor-pointer rounded text-xl font-bold tracking-tight">
        More{' '}
        <span className="ml-2 text-sm font-normal text-muted">Moods, length and what is noted</span>
      </summary>
      <div className="mt-6 space-y-6">
        {counterparts.map((person, index) => (
          <Moods
            key={index}
            person={person}
            onChange={(moods) => {
              onPersonChange(index, { ...person, moods })
            }}
          />
        ))}
        <div>
          <p className="flex justify-between text-sm font-medium">
            <span>Longest conversation</span>
            <output>{limits.max_turns} messages</output>
          </p>
          <Slider
            label="Longest conversation"
            value={limits.max_turns}
            min={FEWEST_MESSAGES}
            max={MOST_MESSAGES}
            onChange={(max_turns) => {
              onChange({ limits: { ...limits, max_turns } })
            }}
          />
        </div>
        {outcomes.slice(1).map((outcome, index) => (
          <TextField
            key={outcome.name}
            label={`Also noted: ${words(outcome.name).toLowerCase()}${outcome.categories ? ` (${outcome.categories.map(words).join(', ')})` : ''}`}
            value={outcome.description}
            onChange={(description) => {
              onChange({
                outcomes: outcomes.map((o, i) => (i === index + 1 ? { ...o, description } : o)),
              })
            }}
          />
        ))}
      </div>
    </details>
  )
}

/** One mood per line. Blank lines may be typed, but they are not moods. */
function Moods({ person, onChange }: { person: Persona; onChange: (moods: string[]) => void }) {
  const saved = person.moods.join('\n')
  const [typed, setTyped] = useState(saved)
  return (
    <TextField
      label={`Moods ${person.name} could be in, one per line`}
      rows={3}
      value={toMoods(typed).join('\n') === saved ? typed : saved}
      onChange={(text) => {
        setTyped(text)
        onChange(toMoods(text))
      }}
    />
  )
}

function toMoods(text: string): string[] {
  return text
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
}
