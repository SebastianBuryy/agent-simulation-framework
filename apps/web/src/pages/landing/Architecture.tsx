import { type CSSProperties, useRef } from 'react'
import { Anchor } from './Anchor'
import { useStep } from './useStep'

/** From top to bottom. `parts` are drawn on the layer. */
const LAYERS = [
  {
    name: 'Browser',
    parts: ['Editor', 'Live view', 'Report', 'Replay'],
    text: 'React and TypeScript. Conversations appear while they are being spoken, and any of them can be replayed later.',
    details: [
      'Live updates over server-sent events',
      'API types generated from the backend, so the two can’t drift apart',
      'This page draws its strings with plain WebGL, without a 3D library',
    ],
  },
  {
    name: 'API',
    parts: ['Scenarios', 'Simulations', 'Event stream', 'SQLite'],
    text: 'FastAPI, async from top to bottom, on one SQLite file. There is nothing else to install or to host.',
    details: [
      'Saves every conversation as soon as it ends',
      'A simulation that was cut off keeps what it has',
      'Keys stay in your settings and never reach the database',
    ],
  },
  {
    name: 'Engine',
    parts: ['Builder', 'Loop', 'Judge', 'Report'],
    text: 'Typed Python without an agent framework. It turns your description into people, plays them against each other, judges each ending and writes the plan.',
    details: [
      'Rules pick who speaks next, also in a group',
      'The same seed brings back the same people',
      'Plain tested functions do the statistics, never a model',
    ],
  },
  {
    name: 'Models',
    parts: ['Ollama', 'DeepSeek', 'Gemini', 'Claude'],
    text: 'Anything that speaks the OpenAI API, from an 8 GB graphics card at home to a hosted model for cents.',
    details: [
      'Every structured answer is checked against a schema',
      'Two attempts to repair a bad one, then it counts as failed',
      'Each simulation stops at the budget you set',
    ],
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
              {LAYERS.map(({ name, parts }, i) => (
                <div
                  key={name}
                  className="slab"
                  data-on={i === open}
                  style={{ '--i': LAYERS.length - 1 - i } as CSSProperties}
                >
                  <b>{name}</b>
                  <div>
                    {parts.map((part) => (
                      <i key={part}>{part}</i>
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
            {LAYERS.map(({ name, text, details }, i) => (
              <li key={name} data-on={i === open}>
                <button
                  type="button"
                  aria-current={i === open ? 'step' : undefined}
                  onClick={() => scrollToLayer(i)}
                >
                  {name}
                </button>
                <div>
                  <div>
                    <p className="soft">{text}</p>
                    <ul>
                      {details.map((detail) => (
                        <li key={detail}>{detail}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  )
}
