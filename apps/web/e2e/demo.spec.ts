import { expect, type Page, test } from '@playwright/test'
import { expectSoundPage } from './sound'

const SCENES = 6
const LINKS = [
  ['Demo', 'Mia wants her 600 pounds back.'],
  ['How It Works', 'Leo doesn’t say yes to be nice'],
  ['Architecture', 'Four layers, and it all runs on your computer'],
  ['Action Plan', 'By morning you know what to say'],
  ['Conversations', 'Which one are you dreading?'],
] as const

const NIGHT = [
  'Mia wants her 600 pounds back.',
  'That was one of 66.',
  'What you say has to matter',
  'Four layers, and it all runs on your computer',
  'A whole night for eleven cents',
]
const DAY = ['By morning you know what to say', 'Which one are you dreading?']

let errors: string[] = []
test.beforeEach(({ page }) => {
  errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => {
    const isResource = message.text().startsWith('Failed to load resource')
    if (message.type() === 'error' && !isResource) errors.push(message.text())
  })
  page.on('response', (response) => {
    if (response.status() >= 400) errors.push(response.url())
  })
})
test.afterEach(() => expect(errors).toEqual([]))

/** How far the top of a section is from the top of the window. */
const distance = (page: Page, heading: string) =>
  page
    .getByRole('heading', { name: heading })
    .evaluate((h2) => Math.abs(h2.closest('section')?.getBoundingClientRect().top ?? Infinity))

test('the front page is sound from night to morning', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Once tomorrow.')
  await expectSoundPage(page)
  for (const heading of NIGHT) {
    await page.getByRole('heading', { name: heading }).scrollIntoViewIfNeeded()
    await expectSoundPage(page)
  }
  for (const heading of DAY) {
    await page.getByRole('heading', { name: heading }).scrollIntoViewIfNeeded()
    // The sky is one for the whole page, and the light text of the night is far out of view by day.
    await expectSoundPage(page, { except: 'section:not([data-stage="5"])' })
  }
})

test('the navbar leads to the top of each section', async ({ page, isMobile }) => {
  await page.goto('/')
  const isSmall = isMobile || (page.viewportSize()?.width ?? 0) < 1000
  for (const [name, heading] of LINKS) {
    // The navbar hides while reading down, and comes back on the way up.
    await page.evaluate(() => scrollTo(0, 0))
    if (isSmall) await page.getByRole('button', { name: 'Menu' }).click()
    await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name, exact: true }).click()
    await expect.poll(() => distance(page, heading)).toBeLessThan(3)
  }
})

test('the footer leads back to the start of the night', async ({ page }) => {
  await page.goto('/#conversations')
  await page.getByRole('link', { name: 'Back to 23:48' }).click()
  await expect.poll(() => page.evaluate(() => scrollY)).toBe(0)
  await expect(page.locator('.clock')).toHaveText('23:48')
})

test('the footer leads to the privacy page', async ({ page }) => {
  await page.goto('/#conversations')
  await page.getByRole('link', { name: 'Privacy' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Privacy' })).toBeVisible()
  await expectSoundPage(page)
  await page.reload()
  await expect(page.getByRole('heading', { level: 1, name: 'Privacy' })).toBeVisible()
})

test('a link to a section opens there', async ({ page }) => {
  await page.goto('/#architecture')
  await expect
    .poll(() => distance(page, 'Four layers, and it all runs on your computer'))
    .toBeLessThan(3)
})

test('a link to a section still opens there when the font comes late', async ({ page }) => {
  await page.route('**/*.woff2', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500))
    await route.continue()
  })
  await page.goto('/#architecture')
  await page.evaluate(() => document.fonts.ready)
  await expect
    .poll(() => distance(page, 'Four layers, and it all runs on your computer'))
    .toBeLessThan(3)
})

test('leads to the report and back, and leaves no styles behind', async ({ page }) => {
  await page.goto('/')
  const report = page.getByRole('link', { name: 'Open the full report' })
  // The router remembers where it was once it has heard of the scroll, which takes a frame or two.
  await report.scrollIntoViewIfNeeded()
  await page.evaluate(
    () => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))),
  )
  await report.click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(/: \d+ of \d+/)
  await expect(page.getByRole('button', { name: 'Run more' })).toHaveCount(0)
  await expect(page.locator('html')).not.toHaveClass(/is-night/)
  await expectSoundPage(page)

  await page.goBack()
  await expect(page.getByRole('heading', { name: 'That was one of 66.' })).toBeInViewport()
})

test('a report leads back to a section of the front page', async ({ page, isMobile }) => {
  test.skip(isMobile || (page.viewportSize()?.width ?? 0) < 640, 'Phones have no such links')
  await page.goto('/simulations/friend_loan')
  await page.getByRole('link', { name: 'How It Works' }).click()
  await expect.poll(() => distance(page, 'Leo doesn’t say yes to be nice')).toBeLessThan(3)
})

test('the conversation that is played can be read', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('link', { name: 'Read the full conversation' }).click()
  await expect(page.getByText(/I['’]ll pay you 150/)).toBeVisible()
})

test('every result can be reached with the keyboard', async ({ page }) => {
  await page.goto('/')
  const group = page.getByRole('toolbar', { name: 'Make it easy to pay, 22 conversations' })
  await expect(group.getByRole('button')).toHaveCount(22)
  await group.getByRole('button').first().focus()
  await page.keyboard.press('End')
  await expect(group.getByRole('button').last()).toBeFocused()
  await expect(page.locator('.peek')).toContainText('Leo: “')
  await page.keyboard.press('Escape')
  await expect(page.locator('.peek')).toHaveCount(0)
})

test('shows the results without WebGL', async ({ page }) => {
  await page.addInitScript(() => {
    HTMLCanvasElement.prototype.getContext = () => null
  })
  await page.goto('/')
  await expect(page.locator('.night')).toHaveAttribute('data-plain')
  const bar = page.getByRole('toolbar').first().getByRole('button').first()
  await bar.scrollIntoViewIfNeeded()
  expect(await bar.evaluate((button) => getComputedStyle(button, '::before').width)).toBe('3px')
  await expectSoundPage(page)
})

test('every conversation on the front page has a report and a set-up', async ({ page }) => {
  await page.goto('/')
  const rows = page.locator('.rows a')
  await expect(rows).toHaveCount(SCENES)
  const reports = await rows.evaluateAll((links) => links.map((a) => a.getAttribute('href') ?? ''))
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

test('with reduced motion the conversation waits at its end', async ({ page }) => {
  await page.goto('/#one')
  await expect(page.getByText('Leo agrees', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Play again' })).toBeVisible()
  await page.getByRole('button', { name: 'Message 1, Mia' }).click()
  await expect(page.getByText('Mia asks', { exact: true })).toBeVisible()
})

test.describe('with motion', () => {
  test.use({ contextOptions: { reducedMotion: 'no-preference' } })

  test('the conversation plays by itself in view, and can be paused', async ({ page }) => {
    await page.goto('/')
    const line = page.locator('.line[data-now=true] p')
    await expect(line).toContainText('Hey, good to see you')
    await page.getByRole('link', { name: 'Watch one happen' }).click()
    await expect(line).toContainText('my rent goes up in January', { timeout: 15_000 })

    await page.getByRole('button', { name: 'Message 6, Leo' }).click()
    await page.getByRole('button', { name: 'Pause' }).click()
    await expect(page.getByRole('button', { name: 'Play', exact: true })).toBeVisible()
    await expect(line).toContainText("I'll pay you 150 a month")
  })
})
