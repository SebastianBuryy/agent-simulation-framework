import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

const TEMPLATES = ['salary_negotiation', 'layoff_notice', 'investor_pitch', 'parent_driving']

/** Fails on accessibility violations and on content wider than the screen. */
async function expectSoundPage(page: Page, { except }: { except?: string } = {}) {
  const checker = new AxeBuilder({ page })
  const { violations } = await (except ? checker.exclude(except) : checker).analyze()
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.html).join(' ')}`)).toEqual([])
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
  expect(overflow).toBeLessThanOrEqual(0)
}

/** Picks the scripted provider, which needs no model. */
async function chooseDemo(page: Page) {
  await page.getByRole('combobox', { name: 'Model' }).click()
  await page.getByRole('option', { name: /Demo/ }).click()
}

test('rehearse a conversation from the home page to a replay', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await expectSoundPage(page)

  await page.getByRole('main').getByRole('link', { name: /Ask for a raise, with/ }).click()
  await chooseDemo(page)
  await expect(page.getByRole('form', { name: 'Run' })).toContainText('Conversations20')
  await page.getByRole('button', { name: 'Start simulation' }).click()

  await expect(page.getByRole('list', { name: /messages/ }).first()).toBeVisible()
  // Messages are faint while they fade in.
  await expectSoundPage(page, { except: '[aria-label$="messages"]' })
  await expect(page.getByRole('heading', { name: /^It (worked|didn’t work)/ })).toBeVisible({
    timeout: 20_000,
  })
  await expect(page.getByRole('link', { name: /, try \d+, goal/ })).toHaveCount(20)
  for (const tab of await page.getByRole('tab').all()) {
    await tab.click()
    await expectSoundPage(page)
  }

  await page.getByRole('link', { name: /^Impact first, try 1,/ }).click()
  await expect(page.getByRole('heading', { name: 'How it ended' })).toBeVisible()
  await expect(page.getByRole('region', { name: 'Conversation' })).toContainText(/\w+ \w+ \w+/)
  await expectSoundPage(page)
})

test('the report can be filtered down to the conversations behind a number', async ({ page }) => {
  await page.goto('/rehearse/salary_negotiation')
  await chooseDemo(page)
  await page.getByRole('button', { name: 'Start simulation' }).click()
  const listed = (count: number) =>
    page.getByRole('heading', { name: `Conversations (${count})`, exact: true })
  await page.getByRole('tab', { name: 'All conversations' }).click({ timeout: 20_000 })
  await expect(listed(20)).toBeVisible()

  await page.getByRole('radio', { name: 'Impact first' }).click()
  await expect(listed(5)).toBeVisible()
  await page.getByRole('radio', { name: 'All approaches' }).click()
  await expect(listed(20)).toBeVisible()

  await page.getByRole('tab', { name: 'What they pushed back on' }).click()
  const concern = page.getByRole('button', { name: /The timing is wrong/ })
  const count = /of (\d+) met/.exec((await concern.textContent()) ?? '')?.[1]
  await concern.click()
  await expect(listed(Number(count))).toBeVisible()
})

test('stopping keeps the finished conversations', async ({ page }) => {
  await page.goto('/rehearse/layoff_notice')
  await chooseDemo(page)
  await page.getByRole('slider').press('End')
  await page.getByRole('button', { name: 'Start simulation' }).click()
  await page.getByRole('button', { name: 'Stop here' }).click()
  await expect(page.getByText(/stopped/i).first()).toBeVisible()
})

test('an impossible number blocks the start and says why', async ({ page }) => {
  await page.goto('/rehearse/salary_negotiation')
  await page.getByLabel('Current salary').fill('')
  await expect(page.getByRole('alert')).toContainText('current salary')
  await expect(page.getByRole('button', { name: 'Start simulation' })).toBeDisabled()
})

test('edit a scenario of your own, run it and see who turned up', async ({ page, request }) => {
  // Drafted through the API, so that a local model is never used here.
  const data = { description: 'My flatmate owes me money', provider: 'fake' }
  const { id } = (await (await request.post('/api/scenarios', { data })).json()) as { id: string }
  await page.goto('/')
  await expect(page.getByRole('form', { name: 'Describe your conversation' })).toBeVisible()
  await page.locator(`a[href="/scenarios/${id}"]`).click()

  const tom = page.getByRole('region', { name: 'Tom', exact: true })
  await expect(tom).toBeVisible()
  await expectSoundPage(page)
  await tom.getByLabel('What only Tom knows').fill('Be nice.')
  await expect(page.getByText(/they will agree to almost anything/)).toBeVisible()
  await tom.getByRole('slider', { name: 'Tom, cold to warm, lowest' }).press('Home')
  await page.getByLabel('Name of approach 1').fill('Show the bills')
  await expect(page.getByRole('status').first()).toHaveText('Saved')
  await page.reload()
  await expect(page.getByLabel('Name of approach 1')).toHaveValue('Show the bills')

  await chooseDemo(page)
  await page.getByRole('button', { name: 'Start simulation' }).click()
  await page.getByRole('tab', { name: 'What may have mattered' }).click({ timeout: 20_000 })
  await expect(page.getByRole('heading', { name: 'Which Tom you met' })).toBeVisible()
  await expectSoundPage(page)
  await page.getByRole('link', { name: 'Edit and run again' }).click()
  await expect(page.getByLabel('Name of approach 1')).toHaveValue('Show the bills')
})

for (const template of TEMPLATES) {
  test(`the ${template} brief is accessible`, async ({ page }) => {
    await page.goto(`/rehearse/${template}`)
    await expect(page.getByRole('button', { name: 'Start simulation' })).toBeVisible()
    await expectSoundPage(page)
  })
}
