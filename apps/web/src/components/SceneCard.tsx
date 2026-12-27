import type { ReactNode } from 'react'
import type { TemplateSummary, TurnMark } from '../api/generated/types.gen'
import { lineFor } from '../lib/lines'
import { Figure } from './Figure'

const ROWS = 16

/** The look of a link around a `SceneCard`. The link names the scene with `data-scene`. */
export const sceneCardClass =
  'scene group flex h-full flex-col rounded-[1.75rem] p-6 transition duration-300 ease-out-soft hover:-translate-y-1 hover:shadow-lift sm:p-9'

/** A template by its dreaded line, with a few real conversations drawn below. */
export function SceneCard({
  template,
  samples,
  children,
}: {
  template: TemplateSummary
  samples: TurnMark[][]
  children?: ReactNode
}) {
  return (
    <>
      <span className="voice max-w-[15ch] text-[clamp(2.25rem,3.9vw,4rem)]">
        {lineFor(template.id, template.title)}
      </span>
      <span className="mt-4 text-lg leading-snug">
        {template.title}, with {template.counterparts.map((person) => person.name).join(' and ')}
      </span>
      <span className="mt-auto flex gap-3 pt-9 sm:gap-5" aria-hidden="true">
        {samples.map((turns, index) => (
          <Figure
            key={index}
            turns={turns}
            protagonist={template.protagonist.name}
            rows={ROWS}
            className="h-24 min-w-0 flex-1 sm:h-28"
          />
        ))}
      </span>
      {children}
    </>
  )
}
