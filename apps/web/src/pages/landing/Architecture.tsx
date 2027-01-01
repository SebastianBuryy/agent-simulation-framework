import { type CSSProperties, useRef } from 'react'
import { Anchor } from './Anchor'
import { night } from './night'
import { useStep } from './useStep'

/** From top to bottom. `blocks` is how many shapes are drawn on the layer. */
const LAYERS = [
  {
    name: 'Browser',
    blocks: 18,
    text: 'React and TypeScript. Conversations appear while they are being spoken, streamed over server-sent events, and any of them can be replayed later.',
  },
  {
    name: 'API',
    blocks: 6,
    text: 'FastAPI on one SQLite file. It saves every message and never stores your keys.',
  },
  {
    name: 'Engine',
    blocks: 4,
    text: 'Plain Python, without an agent framework. It runs the loop, picks who speaks by rule, checks every model answer against a schema, and stops at your budget.',
  },
  {
    name: 'Models',
    blocks: 4,
    text: 'Anything that speaks the OpenAI API. Ollama on your own machine is free, and a hosted model costs cents.',
  },
]
const SPARKS = 4

export function Architecture() {
  const section = useRef<HTMLElement>(null)
  const open = useStep(section, LAYERS.length)

  const scrollToLayer = (i: number) => {
    const box = section.current?.getBoundingClientRect()
    if (!box) return
    const length = box.height - innerHeight
    scrollTo({ top: scrollY + box.top + (length * (i + 0.5)) / LAYERS.length })
  }

  return (
    <section className="built" ref={section} data-stage="4" data-minute="318">
      <Anchor id="architecture" />
      <div className="pin">
        <h2>Four layers, and it all runs on your computer</h2>
        <div className="arch">
          <div className="iso" aria-hidden="true">
            <div className="stack">
              {LAYERS.map(({ name, blocks }, i) => (
                <div
                  key={name}
                  className="slab"
                  data-layer={name}
                  data-on={i === open}
                  style={{ '--i': LAYERS.length - 1 - i } as CSSProperties}
                >
                  <b>{name}</b>
                  <div>
                    {Array.from({ length: blocks }, (_, block) => (
                      <i key={block} />
                    ))}
                  </div>
                </div>
              ))}
              {Array.from({ length: SPARKS }, (_, i) => (
                <i key={i} className="spark" />
              ))}
            </div>
          </div>
          <ol className="layers">
            {LAYERS.map(({ name, text }, i) => (
              <li key={name} data-on={i === open}>
                <button
                  type="button"
                  aria-current={i === open ? 'step' : undefined}
                  onClick={() => scrollToLayer(i)}
                >
                  {name}
                </button>
                <div>
                  <p className="soft">{text}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  )
}

export function Cost() {
  const facts = [
    {
      value: `${Math.floor(night.seconds / 60)} min ${night.seconds % 60} s`,
      text: `for Mia’s ${night.runs.length} conversations, on a hosted model`,
    },
    { value: `$${night.costUsd.toFixed(2)}`, text: 'for all of them, judged and summed up' },
    {
      value: night.calls.toLocaleString('en'),
      text: 'model calls, each one with a limit on retries',
    },
  ]
  return (
    <section className="cost" data-stage="4" data-minute="338">
      <Anchor id="cost" />
      <h2 className="sr-only">What it costs</h2>
      <ul>
        {facts.map(({ value, text }) => (
          <li key={text}>
            <b>{value}</b> <span className="soft">{text}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}
