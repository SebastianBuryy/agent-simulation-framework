import { useSuspenseQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { useState } from 'react'
import { queries } from '../api/client'
import type { TemplateSummary } from '../api/generated/types.gen'
import { Masthead } from '../components/Masthead'
import { Shape } from '../components/Shape'
import samples from '../data/samples.json'
import { bySceneOrder, lineFor } from '../lib/scenes'
import { History } from './History'

const SAMPLES = samples as Record<string, { speaker: string; length: number }[][]>

export function Home() {
  const { data } = useSuspenseQuery(queries.templates)
  const templates = data.toSorted(bySceneOrder)
  const [openId, setOpenId] = useState(templates[0]?.id)

  return (
    <main>
      <div className="flex min-h-svh flex-col">
        <Masthead>
          <a href="#earlier" className="quiet-link">
            Earlier runs
          </a>
        </Masthead>
        <h1 className="page max-w-[72ch] pt-2 pb-8 text-xl leading-snug text-pretty sm:text-2xl">
          Pick the sentence you’re dreading. Rehearse the whole conversation a hundred times,
          and see where it tends to go wrong, before you have it once.
        </h1>
        <ul className="flex grow flex-col">
          {templates.map((template) => (
            <Band
              key={template.id}
              template={template}
              isOpen={template.id === openId}
              onOpen={() => {
                setOpenId(template.id)
              }}
            />
          ))}
        </ul>
      </div>
      <History />
    </main>
  )
}

function Band({
  template,
  isOpen,
  onOpen,
}: {
  template: TemplateSummary
  isOpen: boolean
  onOpen: () => void
}) {
  const others = template.counterparts.map((person) => person.name).join(' and ')
  return (
    <li
      data-scene={template.id}
      data-open={isOpen}
      onPointerEnter={onOpen}
      onFocus={onOpen}
      className="group flex min-h-[7.5rem] transition-[flex-grow] duration-500 ease-voice lg:grow lg:basis-0 lg:data-[open=true]:grow-[3.4]"
    >
      <Link
        to="/rehearse/$templateId"
        params={{ templateId: template.id }}
        className="page relative flex w-full flex-col justify-center gap-6 overflow-hidden pt-9 pb-8 lg:gap-5 lg:py-4"
      >
        <span className="voice relative z-10 max-w-[13ch] text-[clamp(2.9rem,13.5vw,6rem)] transition-[font-stretch] duration-500 ease-voice lg:max-w-none lg:text-[clamp(3rem,5.5vw,6.5rem)] lg:group-data-[open=true]:[font-stretch:100%]">
          “{lineFor(template.id, template.title)}”
        </span>
        <span className="grid grid-rows-[1fr] transition-[grid-template-rows,opacity] duration-500 ease-voice lg:grid-rows-[0fr] lg:opacity-0 lg:group-data-[open=true]:grid-rows-[1fr] lg:group-data-[open=true]:opacity-100">
          <span className="flex min-h-0 flex-col gap-6 overflow-hidden lg:flex-row lg:items-end lg:justify-between lg:gap-10">
            <span className="max-w-[56ch] pb-1 text-lg leading-snug">
              <span className="hidden lg:block">{template.situation}</span>
              <span className="block font-semibold lg:mt-3 underline decoration-2 underline-offset-4">
                Rehearse it with {others}
              </span>
            </span>
            <span className="flex shrink-0 gap-2 sm:gap-4" aria-hidden="true">
              {(SAMPLES[template.id] ?? []).map((turns, index) => (
                <Shape
                  key={index}
                  turns={turns}
                  protagonist={template.protagonist.name}
                  rows={16}
                  className="h-20 min-w-0 flex-1 sm:h-28 lg:w-[4.2vw] lg:flex-none"
                />
              ))}
            </span>
          </span>
        </span>
      </Link>
    </li>
  )
}
