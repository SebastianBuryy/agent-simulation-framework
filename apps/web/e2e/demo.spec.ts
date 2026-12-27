import { expect, test } from '@playwright/test'
import { expectSoundPage } from './sound'

const SCENES = 6

test('opens on a conversation and leads to its report', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Have the hard conversation')
  const chat = page.getByRole('list', { name: /simulated conversation/ })
  await expect(chat.getByText('one small amount and one day')).toBeVisible()
  await expectSoundPage(page)

  await page.getByRole('link', { name: 'Open the full report' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(/: \d+ of \d+/)
  await expect(page.getByRole('button', { name: 'Run more' })).toHaveCount(0)
  await expectSoundPage(page)
})

test('marks the conversation that was played, and every one can be read', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('link', { name: /played above/ }).click()
  await expect(
    page.getByText('I’ll pay you 150').or(page.getByText("I'll pay you 150")),
  ).toBeVisible()
})

test('every conversation on the front page has a report and a set-up', async ({ page }) => {
  await page.goto('/')
  const cards = page.locator('#scenarios li > a')
  await expect(cards).toHaveCount(SCENES)
  const reports = await cards.evaluateAll((links) => links.map((a) => a.getAttribute('href') ?? ''))
  for (const report of reports) {
    // Opened directly, as from a shared link.
    await page.goto(report)
    await expect(page.getByRole('heading', { name: 'Your game plan, step by step' })).toBeVisible()
  }
  await page.getByRole('link', { name: 'See the people and approaches' }).click()
  await expect(page.getByRole('heading', { name: 'Already played' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Start simulation' })).toHaveCount(0)
  await expectSoundPage(page)
})

test.describe('with motion', () => {
  test.use({ contextOptions: { reducedMotion: 'no-preference' } })

  test('the conversation can be paused', async ({ page }) => {
    await page.goto('/')
    const chat = page.getByRole('list', { name: /simulated conversation/ })
    await expect(chat.getByRole('listitem')).toHaveCount(2)
    await page.getByRole('button', { name: 'Pause' }).click()
    await expect(page.getByRole('button', { name: 'Play', exact: true })).toBeVisible()
  })
})
