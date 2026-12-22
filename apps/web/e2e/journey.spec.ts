import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

const TEMPLATES = ['salary_negotiation', 'layoff_notice', 'investor_pitch', 'parent_driving']

/** Fails on accessibility violations and on content wider than the screen. */
async function expectSoundPage(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze()
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.html).join(' ')}`)).toEqual([])
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
  expect(overflow).toBeLessThanOrEqual(0)
}

test('rehearse a conversation from the home page to a replay', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('dreading')
  await expectSoundPage(page)

  await page.getByRole('link', { name: /salary.*Rehearse it with/s }).click()
  await page.getByLabel('Model').selectOption('fake')
  await expect(page.getByRole('status')).toContainText('20 conversations')
  await page.getByRole('button', { name: 'Start rehearsing' }).click()

  await expect(page.getByRole('button', { name: 'Stop here' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'How they ended' })).toBeVisible({ timeout: 20_000 })
  await expect(page.getByText(/In simulation, likely/)).toHaveCount(4)
  await expectSoundPage(page)

  await page.getByRole('link', { name: /try 1, goal/ }).first().click()
  await expect(page.getByRole('heading', { level: 1 })).toContainText('This one')
  await expect(page.getByRole('heading', { name: 'Where it ended' })).toBeVisible()
  await expectSoundPage(page)
})

test('stopping keeps the finished conversations', async ({ page }) => {
  await page.goto('/rehearse/layoff_notice')
  await page.getByLabel('Model').selectOption('fake')
  await page.getByRole('slider').fill('10')
  await page.getByRole('button', { name: 'Start rehearsing' }).click()
  await page.getByRole('button', { name: 'Stop here' }).click()
  await expect(page.getByText(/You stopped this after/)).toBeVisible()
})

test('an impossible number blocks the start and says why', async ({ page }) => {
  await page.goto('/rehearse/salary_negotiation')
  const blank = page.getByRole('spinbutton').first()
  await blank.fill('')
  await expect(page.getByRole('status')).toContainText('Check')
  await expect(page.getByRole('button', { name: 'Start rehearsing' })).toBeDisabled()
})

for (const template of TEMPLATES) {
  test(`the ${template} brief is accessible`, async ({ page }) => {
    await page.goto(`/rehearse/${template}`)
    await expect(page.getByRole('button', { name: 'Start rehearsing' })).toBeVisible()
    await expectSoundPage(page)
  })
}
