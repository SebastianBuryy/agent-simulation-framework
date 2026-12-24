import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig } from '@playwright/test'

// Set E2E_PORT to run the tests from two checkouts at once.
const PORT = Number(process.env.E2E_PORT ?? 8123)
const database = join(tmpdir(), `convosim-e2e-${PORT}-${Date.now()}.db`).replaceAll('\\', '/')

/** Runs against the built app, as a user would. Build it first with `npm run build`. */
export default defineConfig({
  testDir: 'e2e',
  forbidOnly: Boolean(process.env.CI),
  // The server plays one simulation at a time.
  workers: 1,
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    channel: process.env.CI ? undefined : 'msedge',
    contextOptions: { reducedMotion: 'reduce' },
  },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1440, height: 900 } } },
    { name: 'mobile', use: { viewport: { width: 390, height: 844 }, hasTouch: true } },
  ],
  webServer: {
    command: 'uv run --no-sync convosim-web',
    url: `http://127.0.0.1:${PORT}/api/templates`,
    env: {
      CONVOSIM_PORT: String(PORT),
      CONVOSIM_DATABASE_URL: `sqlite+aiosqlite:///${database}`,
      CONVOSIM_FAKE_DELAY_S: '0.05',
    },
  },
})
