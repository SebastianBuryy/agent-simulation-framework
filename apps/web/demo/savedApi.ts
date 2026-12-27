import { copyFileSync, readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import type { Plugin } from 'vite'
import type {
  Run,
  Scenario,
  SimulationDetail,
  TemplateSummary,
} from '../src/api/generated/types.gen'

type Saved = {
  summary: TemplateSummary
  template: Scenario
  simulation: SimulationDetail
  runs: Record<string, Run>
}

const DATA = join(import.meta.dirname, 'data')

/** Every answer of the API that the demo needs, by the path of its file. */
export function answers(): Map<string, string> {
  const files = new Map<string, unknown>()
  const templates: TemplateSummary[] = []
  for (const name of readdirSync(DATA)) {
    const saved = JSON.parse(readFileSync(join(DATA, name), 'utf8')) as Saved
    const { summary, template, simulation, runs } = saved
    templates.push(summary)
    files.set(`api/templates/${summary.id}.json`, template)
    files.set(`api/simulations/${summary.id}.json`, simulation)
    for (const [id, run] of Object.entries(runs)) {
      files.set(`api/simulations/${summary.id}/runs/${id}.json`, run)
    }
  }
  files.set('api/templates.json', templates)
  // Nothing can be run or written in the demo.
  files.set('api/providers.json', [])
  files.set('api/scenarios.json', [])
  return new Map([...files].map(([path, answer]) => [path, JSON.stringify(answer)]))
}

/** Puts the saved answers where the demo looks for them, while developing and in a build. */
export function savedApi(): Plugin {
  return {
    name: 'saved-api',
    configureServer(server) {
      const files = answers()
      server.middlewares.use((request, response, next) => {
        const answer = files.get((request.url ?? '').slice(1))
        if (answer === undefined) {
          next()
          return
        }
        response.setHeader('content-type', 'application/json')
        response.end(answer)
      })
    },
    generateBundle() {
      for (const [fileName, source] of answers()) {
        this.emitFile({ type: 'asset', fileName, source })
      }
    },
    // A file server answers an unknown path with this page, and the app then finds its way.
    writeBundle({ dir }) {
      if (dir) copyFileSync(join(dir, 'index.html'), join(dir, '404.html'))
    },
  }
}
