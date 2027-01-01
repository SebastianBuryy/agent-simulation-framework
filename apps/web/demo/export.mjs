// Saves the last finished simulation of every template from a running app, for the demo to show.
// The first few conversations are also drawn on the home page of the app.
// Usage: node demo/export.mjs [http://localhost:8000]
import { readFile, writeFile } from 'node:fs/promises'

const app = process.argv[2] ?? 'http://localhost:8000'
const AT_ONCE = 8
const SAMPLES = new URL('../src/data/samples.json', import.meta.url)
const SAMPLE = { runs: 7, turns: 16 }

async function get(path) {
  const response = await fetch(`${app}/api${path}`)
  if (!response.ok) throw new Error(`${path} answered ${response.status}`)
  return response.json()
}

/** The runs of a simulation by id, a few at a time. */
async function runsOf(simulation) {
  const waiting = simulation.runs.map((run) => run.id)
  const saved = {}
  async function next() {
    for (let id = waiting.shift(); id; id = waiting.shift()) {
      saved[id] = await get(`/simulations/${simulation.id}/runs/${id}`)
    }
  }
  await Promise.all(Array.from({ length: AT_ONCE }, next))
  return Object.fromEntries(simulation.runs.map((run) => [run.id, saved[run.id]]))
}

const samples = JSON.parse(await readFile(SAMPLES, 'utf8'))
const [templates, simulations] = await Promise.all([get('/templates'), get('/simulations')])
for (const summary of templates) {
  const newest = simulations
    .filter((s) => s.template_id === summary.id && s.status === 'finished')
    .sort((a, b) => b.created_at.localeCompare(a.created_at))[0]
  if (!newest) {
    console.warn(`${summary.id}: no finished simulation, so its file stays as it is`)
    continue
  }
  // Named after its template, so that links keep working when it is saved again.
  const id = summary.id
  const simulation = await get(`/simulations/${newest.id}`)
  // Nothing can be run in the demo, so the advice to run more has no place in it.
  const { report } = simulation
  report.comparison_note = report.comparison_note.replace(/ Run more to [^.]+\.$/, '')
  const saved = {
    summary,
    template: await get(`/templates/${id}`),
    simulation: { ...simulation, id },
    runs: await runsOf(simulation),
  }
  await writeFile(new URL(`data/${id}.json`, import.meta.url), `${JSON.stringify(saved)}\n`)
  samples[id] = simulation.runs
    .slice(0, SAMPLE.runs)
    .map((run) => run.shape.filter((turn) => turn.speaker !== 'system').slice(0, SAMPLE.turns))
  console.log(`${id}: ${simulation.runs.length} conversations`)
}
await writeFile(SAMPLES, `${JSON.stringify(samples)}\n`)
