import type { Hint, Persona } from '../../api/generated/types.gen'
import { Portrait } from '../../components/Portrait'
import { TraitRanges, Versions } from '../../components/Traits'
import { usual } from '../../lib/traits'
import { Hints, TextField } from './fields'

/** Someone in the conversation: who they are, what they keep to themselves and how they vary. */
export function PersonCard({
  person,
  path,
  hints,
  isYou = false,
  onChange,
}: {
  person: Persona
  /** Where the person is in the scenario, which is how hints refer to them. */
  path: string
  hints: Hint[]
  isYou?: boolean
  onChange: (person: Persona) => void
}) {
  const about = (field: string) => hints.filter((hint) => hint.field === `${path}.${field}`)
  const name = person.name || 'this person'
  return (
    <section
      aria-label={isYou ? `${name}, you` : name}
      className="grid grid-cols-1 gap-x-8 gap-y-6 rounded-card border border-line bg-surface p-6 shadow-card lg:grid-cols-[1fr_19rem]"
    >
      <div className="min-w-0 space-y-4">
        <div className="flex items-start gap-5">
          <Portrait
            name={person.name}
            levels={usual(person.traits)}
            isYou={isYou}
            className="size-24"
          />
          <div className="grid min-w-0 grow grid-cols-1 gap-3 sm:grid-cols-2">
            <TextField
              label={isYou ? 'Name (you)' : 'Name'}
              value={person.name}
              hints={about('name')}
              onChange={(value) => {
                onChange({ ...person, name: value.replace(/\n/g, '') })
              }}
            />
            <TextField
              label="Role"
              value={person.role}
              onChange={(role) => {
                onChange({ ...person, role })
              }}
            />
          </div>
        </div>
        <TextField
          label="What everyone knows"
          rows={2}
          value={person.public_profile}
          onChange={(public_profile) => {
            onChange({ ...person, public_profile })
          }}
        />
        <TextField
          label={isYou ? 'What only you know' : `What only ${name} knows`}
          rows={3}
          value={person.private_brief}
          hints={about('private_brief')}
          onChange={(private_brief) => {
            onChange({ ...person, private_brief })
          }}
        />
        {!isYou && (
          <>
            <TextField
              label={`Why ${name} is against it at first`}
              rows={2}
              value={person.reason ?? ''}
              hints={about('reason')}
              onChange={(reason) => {
                onChange({ ...person, reason })
              }}
            />
            <TextField
              label="What is really behind it"
              rows={2}
              value={person.worry ?? ''}
              hints={about('worry')}
              onChange={(worry) => {
                onChange({ ...person, worry })
              }}
            />
            <p className="text-sm leading-relaxed text-muted">
              {name} agrees only once enough of this has been answered. How much is enough depends
              on their character. Leave both empty for someone who just joins in.
            </p>
          </>
        )}
        {isYou && (
          <p className="text-sm leading-relaxed text-muted">
            Your words change with the approach being tried. You can only bring up what is written
            here. A draft makes up facts you did not give, so replace those with real ones.
          </p>
        )}
      </div>
      <div className="min-w-0 rounded-xl bg-sunken p-5">
        <h2 className="font-bold tracking-tight">
          {isYou ? 'How you come across' : 'Character'}
        </h2>
        <p className="mt-1 mb-4 text-sm text-muted">
          {isYou
            ? 'Set how far you could go each way. The report shows what worked better. Every approach is tried with the same versions of you.'
            : 'Set how far each trait can go. Every conversation picks a point in between.'}
        </p>
        <TraitRanges
          person={name}
          ranges={person.traits}
          onChange={(traits) => {
            onChange({ ...person, traits })
          }}
        />
        <p className="mt-4 mb-2 text-sm text-muted">
          {isYou ? 'Some versions of you:' : `Some versions of ${name} you may meet:`}
        </p>
        <Versions person={person.name} ranges={person.traits} />
        <Hints hints={about('traits')} />
      </div>
    </section>
  )
}
