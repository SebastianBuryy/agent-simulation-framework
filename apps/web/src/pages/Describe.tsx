import { useIsMutating, useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { askQuestions, createScenario, queries } from '../api/client'
import type { Answered, ScenarioSummary } from '../api/generated/types.gen'
import { Button } from '../components/Controls'
import { ModelSelect } from '../components/ModelSelect'
import { Portrait } from '../components/Portrait'
import { useKept } from '../components/useKept'
import { useProvider } from '../components/useProvider'
import { Questions } from './Questions'

const LONGEST = 4000
const ASKING = ['draft', 'ask']
const DRAFTING = ['draft', 'write']

/** Turns the user's own words into a scenario they can edit, after a few questions. */
export function Describe() {
  const { providers, provider, choose } = useProvider()
  const [description, setDescription] = useKept('description', '')
  // Null until the questions are here.
  const [answers, setAnswers] = useKept<Answered[] | null>('answers', null)
  const navigate = useNavigate()
  const client = useQueryClient()
  const ask = useMutation({
    mutationKey: ASKING,
    mutationFn: askQuestions,
    onSuccess: (questions) => {
      setAnswers(questions.map((question) => ({ question, answer: '' })))
    },
  })
  const create = useMutation({
    mutationKey: DRAFTING,
    mutationFn: createScenario,
    onSuccess: (saved) => {
      client.setQueryData(queries.scenario(saved.id).queryKey, saved)
      void client.invalidateQueries({ queryKey: queries.scenarios.queryKey, exact: true })
    },
  })
  // Also true for what was asked for before leaving this page and coming back.
  const isAsking = useIsMutating({ mutationKey: ASKING }) > 0
  const isDrafting = useIsMutating({ mutationKey: DRAFTING }) > 0

  const draft = (name: string, given: Answered[]) => {
    create.mutate(
      { description, answers: given, provider: name },
      {
        // Skipped when the user has moved on. The draft is then in their list.
        onSuccess: ({ id }) => {
          setDescription('')
          setAnswers(null)
          void navigate({ to: '/scenarios/$scenarioId', params: { scenarioId: id } })
        },
      },
    )
  }
  const proceed = (name: string) => {
    if (answers) {
      draft(name, answers)
      return
    }
    ask.mutate(
      { description, provider: name },
      {
        onSuccess: (questions) => {
          if (questions.length === 0) draft(name, [])
        },
      },
    )
  }
  const error = create.error ?? ask.error
  return (
    <form
      aria-label="Describe your conversation"
      className="navy rounded-[1.75rem] p-6 sm:p-9"
      onSubmit={(event) => {
        event.preventDefault()
        if (provider) proceed(provider.name)
      }}
    >
      <label htmlFor="description" className="voice block text-[clamp(1.75rem,3vw,3rem)]">
        Describe your own
      </label>
      <textarea
        id="description"
        required
        rows={3}
        maxLength={LONGEST}
        value={description}
        placeholder="My flatmate Tom owes me 340 euro for bills. I want it back by the end of January, without us falling out."
        onChange={(event) => {
          setDescription(event.target.value)
          // The questions were about something else.
          if (!event.target.value.trim()) setAnswers(null)
        }}
        className="field-on-navy mt-5 rounded-xl p-4 text-lg leading-relaxed"
      />
      {answers && answers.length > 0 && <Questions answers={answers} onChange={setAnswers} />}
      <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-3">
        <Button type="submit" className="text-ink" disabled={isAsking || isDrafting || !provider}>
          {answers || isDrafting ? 'Draft it' : 'Continue'}
        </Button>
        <p className="min-w-0 grow basis-60 text-sm text-white/80" role="status">
          {isAsking
            ? 'Reading it, to see what is missing.'
            : isDrafting
              ? 'Working out who is involved. This can take up to a minute.'
              : (error?.message ?? explain(provider?.name, description, answers !== null))}
        </p>
        {provider && (
          <div className="w-full text-ink sm:w-72">
            <ModelSelect providers={providers} value={provider.name} onChange={choose} />
          </div>
        )}
      </div>
      <p className="mt-5 text-sm text-white/80">
        Saved on this computer. Only a hosted model sees what you write.{' '}
        <Link to="/privacy" className="font-medium text-white underline underline-offset-4">
          Privacy
        </Link>
      </p>
    </form>
  )
}

function explain(provider: string | undefined, description: string, isAsked: boolean): string {
  if (description.length >= LONGEST) {
    return `Only the first ${LONGEST.toLocaleString('en-GB')} characters fit. Check how your text ends.`
  }
  if (provider === 'fake') return 'No model is running, so you will get a ready-made example.'
  return isAsked
    ? 'You can edit everything after.'
    : 'Say who it is with, what you want and what stands in the way. You can edit everything after.'
}

export function OwnScenarios({ scenarios }: { scenarios: ScenarioSummary[] }) {
  if (scenarios.length === 0) return null
  return (
    <section className="mt-10">
      <h2 className="text-xl font-bold tracking-tight">Your scenarios</h2>
      <ul className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {scenarios.map(({ id, title, protagonist, counterparts }) => (
          <li key={id}>
            <Link
              to="/scenarios/$scenarioId"
              params={{ scenarioId: id }}
              className="flex h-full flex-wrap items-center gap-4 rounded-card border border-line bg-surface p-5 shadow-card transition duration-300 ease-out-soft hover:-translate-y-0.5 hover:shadow-lift"
            >
              <span className="flex -space-x-3">
                <Portrait name={protagonist.name} isYou className="size-12 ring-2 ring-white" />
                {counterparts.map((person) => (
                  <Portrait
                    key={person.name}
                    name={person.name}
                    className="size-12 ring-2 ring-white"
                  />
                ))}
              </span>
              <span className="min-w-0 grow basis-32">
                <span className="block font-bold tracking-tight">{title}</span>
                <span className="block text-sm text-muted">
                  With {counterparts.map((person) => person.name).join(' and ')}
                </span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
