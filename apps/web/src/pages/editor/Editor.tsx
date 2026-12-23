import { useMutation, useQueryClient, useSuspenseQuery } from '@tanstack/react-query'
import { getRouteApi, useNavigate } from '@tanstack/react-router'
import { Plus, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { deleteScenario, queries, saveScenario } from '../../api/client'
import type { Hint, Persona, SavedScenario, Scenario } from '../../api/generated/types.gen'
import { Button } from '../../components/Controls'
import { Page } from '../../components/Page'
import { Card } from '../../components/Surface'
import { RunPanel } from '../setup/RunPanel'
import { Hints, TextField } from './fields'
import { More } from './More'
import { PersonCard } from './PersonCard'

const route = getRouteApi('/scenarios/$scenarioId')
const SAVE_AFTER_MS = 700
const MOST_APPROACHES = 4

export function Editor() {
  const { scenarioId } = route.useParams()
  const { data: saved } = useSuspenseQuery(queries.scenario(scenarioId))
  return <Form key={scenarioId} saved={saved} />
}

function Form({ saved }: { saved: SavedScenario }) {
  const [draft, setDraft] = useState(saved.scenario)
  const client = useQueryClient()
  const save = useMutation({
    mutationFn: (scenario: Scenario) => saveScenario(saved.id, scenario),
    onSuccess: (next) => {
      client.setQueryData(queries.scenario(saved.id).queryKey, next)
      void client.invalidateQueries({ queryKey: queries.scenarios.queryKey, exact: true })
      void client.invalidateQueries({ queryKey: ['estimate'] })
    },
  })
  const { mutate } = save
  const isChanged = draft !== saved.scenario && draft !== save.variables
  useEffect(() => {
    if (!isChanged) return
    const timer = setTimeout(() => {
      mutate(draft)
    }, SAVE_AFTER_MS)
    return () => {
      clearTimeout(timer)
    }
  }, [draft, isChanged, mutate])

  const change = (part: Partial<Scenario>) => {
    setDraft((current) => ({ ...current, ...part }))
  }
  const changePerson = (index: number, person: Persona) => {
    change({ counterparts: draft.counterparts.map((p, i) => (i === index ? person : p)) })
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
          <p role="status">
            {save.error?.message ?? (isChanged || save.isPending ? 'Saving' : 'Saved')}
          </p>
          <Delete id={saved.id} />
        </div>
      </header>
      <div className="mt-6 grid grid-cols-1 items-start gap-6 xl:grid-cols-[1fr_22rem]">
        <div className="min-w-0 space-y-6">
          <PersonCard
            person={draft.protagonist}
            path="protagonist"
            hints={saved.hints}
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
              hints={saved.hints}
              onChange={(next) => {
                changePerson(index, next)
              }}
            />
          ))}
          <Approaches scenario={draft} hints={saved.hints} onChange={change} />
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
            </Card>
          )}
          <More scenario={draft} onChange={change} onPersonChange={changePerson} />
        </div>
        <RunPanel
          source={{ scenario_id: saved.id }}
          strategies={draft.strategies.length}
          problem={save.error?.message}
          beforeStart={async () => {
            if (isChanged) await save.mutateAsync(draft)
          }}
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
  return (
    <Card title="Approaches" detail="Each one is played out separately, so you can compare them.">
      <ul className="grid gap-4 md:grid-cols-2">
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
                  onClick={() => {
                    onChange({ strategies: strategies.filter((_, i) => i !== index) })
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
        <Button
          className="mt-4"
          onClick={() => {
            const name = `Approach ${strategies.length + 1}`
            onChange({ strategies: [...strategies, { name, instructions: 'Open with ' }] })
          }}
        >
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
      await navigate({ to: '/' })
      void client.invalidateQueries({ queryKey: queries.scenarios.queryKey })
    },
  })
  return (
    <Button
      disabled={remove.isPending}
      onClick={() => {
        if (isSure) remove.mutate()
        else setIsSure(true)
      }}
    >
      <Trash2 className="size-4" aria-hidden="true" />
      {remove.error?.message ?? (isSure ? 'Delete for good' : 'Delete')}
    </Button>
  )
}
