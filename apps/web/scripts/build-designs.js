/* Builds the earlier designs from their git tags into designs/<number>, for `convosim-web --design`. */
import { execSync } from 'node:child_process'
import { cpSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const TAGS = { 1: 'design-1-poster.1', 2: 'design-2-dashboard' }
const web = join(import.meta.dirname, '..')
const root = join(web, '..', '..')

for (const [number, tag] of Object.entries(TAGS)) {
  const work = mkdtempSync(join(tmpdir(), 'convosim-design-'))
  const run = (command, cwd) => execSync(command, { cwd, stdio: 'inherit' })
  try {
    console.log(`Building design ${number} from ${tag}`)
    run(`git archive --format=tar --output="${join(work, 'web.tar')}" ${tag} apps/web`, root)
    run('tar -xf web.tar', work)
    const source = join(work, 'apps', 'web')
    run('npm ci --no-audit --no-fund', source)
    run('npm run build', source)
    const target = join(web, 'designs', number)
    rmSync(target, { recursive: true, force: true })
    cpSync(join(source, 'dist'), target, { recursive: true })
  } finally {
    rmSync(work, { recursive: true, force: true })
  }
}
