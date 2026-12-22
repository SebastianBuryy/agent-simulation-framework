import { AnimatePresence, motion } from 'motion/react'
import type { ActiveRun } from '../api/generated/types.gen'
import { runNumber } from '../lib/format'

const SHOWN = 2

/** The conversations being played right now, as if overheard. */
export function Now({ runs, protagonist }: { runs: ActiveRun[]; protagonist: string }) {
  return (
    <section className="page grid gap-x-16 gap-y-14 py-16 lg:grid-cols-2" aria-label="Happening now">
      {runs.slice(0, SHOWN).map((run) => (
        <Overheard key={run.id} run={run} protagonist={protagonist} />
      ))}
    </section>
  )
}

function Overheard({ run, protagonist }: { run: ActiveRun; protagonist: string }) {
  const latest = run.turns.slice(-2)
  return (
    <article className="min-h-[22rem]">
      <h2 className="font-semibold">
        {run.strategy}, try {runNumber(run.id)}
      </h2>
      <AnimatePresence initial={false} mode="popLayout">
        {latest.map((turn, index) => (
          <motion.p
            key={turn.index}
            layout="position"
            initial={{ opacity: 0, x: turn.speaker === protagonist ? -40 : 40 }}
            animate={{ opacity: index === latest.length - 1 ? 1 : 0.6, x: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.45, ease: [0.2, 0.8, 0.2, 1] }}
            className={`mt-6 max-w-[36ch] text-2xl leading-snug tracking-tight ${
              turn.speaker === protagonist ? '' : 'ml-[12%] text-them'
            }`}
          >
            <strong className="block text-base tracking-normal">{turn.speaker}</strong>
            {turn.text}
          </motion.p>
        ))}
      </AnimatePresence>
      {latest.length === 0 && <p className="mt-6 text-2xl opacity-60">About to begin</p>}
    </article>
  )
}
