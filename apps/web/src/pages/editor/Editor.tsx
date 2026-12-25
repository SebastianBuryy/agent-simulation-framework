import { useMutation, useQueryClient } from '@tanstack/react-query'
import { getRouteApi, useNavigate } from '@tanstack/react-router'
import { Plus, Trash2 } from 'lucide-react'
import { useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { deleteScenario, queries } from '../../api/client'
import type { Hint, Persona, Scenario } from '../../api/generated/types.gen'
import { Button } from '../../components/Controls'
import { Page } from '../../components/Page'
import { Card } from '../../components/Surface'
import { RunPanel } from '../setup/RunPanel'
import { Hints, TextField } from './fields'
import { More } from './More'
import { PersonCard } from './PersonCard'
import { withLeast } from './least'
import { withPerson } from './people'
import { nextName } from './problems'
import { useDraft } from './useDraft'

const route = getRouteApi('/scenarios/$scenarioId')
const MOST_APPROACHES = 4

export function Editor() {
  const { scenarioId } = route.useParams()
  return <Form key={scenarioId} id={scenarioId} />
}

function Form({ id }: { id: string }) {
  const { scenario: draft, hints, problem, isSaved, save, change } = useDraft(id)
  const changePerson = (index: number, person: Persona) => {
    change(withPerson(draft, index, person))
  }
  const goal = draft.outcomes[0]
  return (
    <Page>
      <header className="scene rounded-[1.75rem] px-6 py-7 sm:px-10 sm:py-9">
        <h1 className="sr-only">Edit {draft.title}</h1>
        <TextField
          label="Title"
          isLabelHidden
          value={draft.title}
          hints={hints.filter((hint) => hint.field === 'title')}
          className="voice -mx-3 w-[calc(100%+1.5rem)] border-transparent bg-transparent py-1 text-[clamp(2.25rem,4.4vw,4.25rem)] hover:bg-white/40 focus:bg-white/70"
          onChange={(title) => {
            change({ title: title.replace(/\n/g, '') })
          }}
        />
        <TextField
          label="Situation, known to everyone"
          isLabelHidden
          value={draft.situation}
          className="-mx-3 mt-2 max-w-[72ch] border-transparent bg-transparent text-lg leading-relaxed hover:bg-white/40 focus:bg-white/70"
          onChange={(situation) => {
            change({ situation })
          }}
        />
        <div className="mt-5 flex flex-wrap items-center gap-4 text-sm">
          <p role="status">{problem ?? (isSaved ? 'Saved' : 'Saving')}</p>
          <Delete id={id} />
        </div>
      </header>
      <div className="mt-6 grid grid-cols-1 items-start gap-6 xl:grid-cols-[1fr_22rem]">
        <div className="min-w-0 space-y-6">
          <PersonCard
            person={draft.protagonist}
            path="protagonist"
            hints={hints}
            isYou
            onChange={(protagonist) => {
              change({ protagonist })
            }}
          />
          {draft.counterparts.map((person, index) => (
            <PersonCard
              key={index}
              person={person}
              path={`counterparts.${index}`}
              hints={hints}
              onChange={(next) => {
                changePerson(index, next)
              }}
            />
          ))}
          <Approaches scenario={draft} hints={hints} onChange={change} />
          {goal && (
            <Card title="Your goal" detail="Every conversation is judged against this sentence.">
              <TextField
                label="Goal"
                isLabelHidden
                rows={2}
                value={goal.description}
                onChange={(description) => {
                  change({ outcomes: [{ ...goal, description }, ...draft.outcomes.slice(1)] })
                }}
              />
              <div className="mt-5">
                <TextField
                  label="The least you would accept"
                  rows={2}
                  value={draft.compromise?.statement ?? ''}
                  onChange={(least) => {
                    change(withLeast(draft, least))
                  }}
                />
              </div>
              <p className="mt-1 text-sm text-muted">
                Optional. Conversations that end here, short of the goal, count as a compromise.
              </p>
            </Card>
          )}
          <More scenario={draft} onChange={change} onPersonChange={changePerson} />
        </div>
        <RunPanel
          source={{ scenario_id: id }}
          strategies={draft.strategies.length}
          problem={problem}
          beforeStart={save}
        />
      </div>
    </Page>
  )
}

function Approaches({
  scenario: { strategies },
  hints,
  onChange,
}: {
  scenario: Scenario
  hints: Hint[]
  onChange: (part: Partial<Scenario>) => void
}) {
  const list = useRef<HTMLUListElement>(null)
  const addButton = useRef<HTMLButtonElement>(null)
  const add = () => {
    flushSync(() => {
      const added = { name: nextName(strategies), instructions: 'Open with ' }
      onChange({ strategies: [...strategies, added] })
    })
    list.current?.lastElementChild?.querySelector('textarea')?.select()
  }
  const remove = (index: number) => {
    flushSync(() => {
      onChange({ strategies: strategies.filter((_, i) => i !== index) })
    })
    addButton.current?.focus()
  }
  return (
    <Card title="Approaches" detail="Each one is played out separately, so you can compare them.">
      <ul ref={list} className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {strategies.map((strategy, index) => {
          const set = (part: Partial<typeof strategy>) => {
            onChange({ strategies: strategies.map((s, i) => (i === index ? { ...s, ...part } : s)) })
          }
          return (
            <li key={index} className="space-y-3 rounded-xl bg-sunken p-5">
              <TextField
                label={`Name of approach ${index + 1}`}
                isLabelHidden
                value={strategy.name}
                className="font-bold"
                hints={hints.filter((h) => h.field === `strategies.${index}.name`)}
                onChange={(name) => {
                  set({ name: name.replace(/\n/g, '') })
                }}
              />
              <TextField
                label={`How approach ${index + 1} goes`}
                isLabelHidden
                rows={4}
                value={strategy.instructions}
                className="text-sm"
                hints={hints.filter((h) => h.field === `strategies.${index}.instructions`)}
                onChange={(instructions) => {
                  set({ instructions })
                }}
              />
              {strategies.length > 1 && (
                <Button
                  aria-label={`Remove ${strategy.name || `approach ${index + 1}`}`}
                  onClick={() => {
                    remove(index)
                  }}
                >
                  Remove
                </Button>
              )}
            </li>
          )
        })}
      </ul>
      <Hints hints={hints.filter((hint) => hint.field === 'strategies')} />
      {strategies.length < MOST_APPROACHES && (
        <Button ref={addButton} className="mt-4" onClick={add}>
          <Plus className="size-4" aria-hidden="true" />
          Add an approach
        </Button>
      )}
    </Card>
  )
}

/** Asks once more before deleting. */
function Delete({ id }: { id: string }) {
  const [isSure, setIsSure] = useState(false)
  const client = useQueryClient()
  const navigate = useNavigate()
  const remove = useMutation({
    mutationFn: () => deleteScenario(id),
    onSuccess: async () => {
      // Changes that were not saved yet have nowhere to go.
      await navigate({ to: '/', ignoreBlocker: true })
      client.removeQueries({ queryKey: queries.scenario(id).queryKey })
    },
  })
  return (
    <Button
      disabled={remove.isPending}
      onBlur={() => {
        setIsSure(false)
      }}
      onClick={(event) => {
        // The second half of a double click is not an answer.
        if (event.detail > 1) return
        if (isSure) remove.mutate()
        else setIsSure(true)
      }}
    >
      <Trash2 className="size-4" aria-hidden="true" />
      {remove.error?.message ?? (isSure ? 'Delete for good' : 'Delete')}
    </Button>
  )
}
