/* Builds the earlier designs from their git tags into designs/<number>, for `convosim-web --design`. */
import { execSync } from 'node:child_process'
import { cpSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import process from 'node:process'

const TAGS = { 1: 'design-1-poster.1', 2: 'design-2-dashboard' }
const web = join(import.meta.dirname, '..')
const root = join(web, '..', '..')

function hasTag(tag) {
  try {
    execSync(`git rev-parse --verify --quiet refs/tags/${tag}`, { cwd: root, stdio: 'ignore' })
    return true
  } catch {
    return false
  }
}

const missing = Object.values(TAGS).filter((tag) => !hasTag(tag))
if (missing.length > 0) {
  console.error(`This copy lacks the git tags the designs are built from: ${missing.join(', ')}.`)
  console.error('Use a full git clone, not a ZIP download or a shallow clone.')
  process.exit(1)
}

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
