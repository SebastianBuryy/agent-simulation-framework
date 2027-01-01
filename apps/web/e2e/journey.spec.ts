import { expect, test, type APIRequestContext, type Locator, type Page } from '@playwright/test'
import type { SavedScenario, Scenario, SimulationDetail } from '../src/api/generated/types.gen'
import { expectSoundPage } from './sound'

/** The headline of a report. It names the best approach, unless there is a tie. */
const RESULT = /^It (worked|didn’t work)|: \d+ of \d+/
const TEMPLATES = [
  'salary_negotiation',
  'friend_loan',
  'rent_increase',
  'parent_driving',
  'layoff_notice',
  'investor_pitch',
]

/** Picks the scripted provider, which needs no model. */
async function chooseDemo(page: Page) {
  await page.getByRole('combobox', { name: 'Model' }).click()
  await page.getByRole('option', { name: /Demo/ }).click()
}

const FINISHED = /, try \d+, (goal met|compromise|not met)/
const goalOf = (page: Page) => page.getByLabel('Goal', { exact: true })
const saveStatus = (page: Page) => page.getByRole('status').first()
const startButton = (page: Page) => page.getByRole('button', { name: 'Start simulation' })

/** A scenario of one's own. Drafted through the API, so that a local model is never used here. */
async function own(request: APIRequestContext, change?: (scenario: Scenario) => Scenario) {
  const data = { description: 'My flatmate owes me money', provider: 'fake' }
  const { id, scenario } = (await (
    await request.post('/api/scenarios', { data })
  ).json()) as SavedScenario
  if (change) await request.put(`/api/scenarios/${id}`, { data: { scenario: change(scenario) } })
  return id
}

async function storedGoal(request: APIRequestContext, id: string) {
  const { scenario } = (await (await request.get(`/api/scenarios/${id}`)).json()) as SavedScenario
  return scenario.outcomes[0]?.description
}

test('rehearse a conversation from the home page to a replay', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await expectSoundPage(page)

  await expect(page).toHaveTitle('Which conversation are you dreading? | convosim')
  await page.getByRole('main').getByRole('link', { name: /Ask for a raise, with/ }).click()
  await chooseDemo(page)
  await expect(page).toHaveTitle(/my salary/)
  await expect(page.getByRole('form', { name: 'Run' })).toContainText('Conversations20')
  await page.getByRole('button', { name: 'Start simulation' }).click()

  await expect(page.getByRole('list', { name: /messages/ }).first()).toBeVisible()
  // Messages are faint while they fade in.
  await expectSoundPage(page, { except: '[aria-label$="messages"]' })
  await expect(page.getByRole('heading', { level: 1, name: RESULT })).toBeVisible({
    timeout: 20_000,
  })
  await expect(page.getByRole('link', { name: FINISHED })).toHaveCount(20)
  await expect(page).toHaveTitle(RESULT)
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

test('the game plan leads to the words behind it and can be taken along', async ({ page }) => {
  await page.goto('/rehearse/salary_negotiation')
  await chooseDemo(page)
  await startButton(page).click()
  const plan = page.getByRole('region', { name: 'Your game plan' })
  await expect(plan).toBeVisible({ timeout: 20_000 })
  await expect(plan.getByRole('tab', { name: /Open like this/ })).toHaveAttribute('aria-selected', 'true')

  await page.context().grantPermissions(['clipboard-read', 'clipboard-write'])
  await plan.getByRole('button', { name: 'Copy' }).click()
  await expect(plan.getByRole('button', { name: 'Copied' })).toBeVisible()
  await expect(plan.getByRole('button', { name: 'Copy', exact: true })).toBeVisible()

  await plan.getByRole('tab', { name: /“/ }).first().click()
  const reaction = plan.getByRole('tabpanel').getByRole('listitem').last()
  const text = await reaction.getByRole('paragraph').last().innerText()

  await page.emulateMedia({ media: 'print' })
  await expect(page.getByText('Ask for a raise: game plan')).toBeVisible()
  await expect(page.getByRole('heading', { level: 1 })).toBeHidden()
  await page.emulateMedia({ media: 'screen' })

  await plan.getByRole('link', { name: 'Read the whole conversation' }).click()
  await expect(page.getByRole('heading', { name: 'How it ended' })).toBeVisible()
  // The same words can come up twice, so only the message that the link leads to counts.
  const linked = page.locator(new URL(page.url()).hash)
  await expect(linked).toContainText(text)
  await expect(linked).toBeInViewport()
})

test('conversations can be added to a finished simulation', async ({ page }) => {
  await page.goto('/rehearse/salary_negotiation')
  await chooseDemo(page)
  await page.getByRole('button', { name: 'Start simulation' }).click()
  const finished = page.getByRole('link', { name: FINISHED })
  const more = page.getByRole('button', { name: 'Run more' })
  await more.click({ timeout: 20_000 })
  await expect(finished).toHaveCount(20)

  const panel = page.getByRole('form', { name: 'Run more' })
  await expect(panel).toContainText('New conversations80')
  await panel.getByRole('slider').press('Home')
  await expect(panel).toContainText('New conversations4')
  await expectSoundPage(page)
  await panel.getByRole('button', { name: 'Add conversations' }).click()

  await expect(page.getByRole('button', { name: 'Stop here' })).toBeVisible()
  await expect(more).toBeVisible({ timeout: 20_000 })
  await expect(finished).toHaveCount(24)
  await expect(page.getByRole('heading', { name: 'Where it went wrong' })).toBeVisible()
})

test('a report can be deleted for good', async ({ page }) => {
  await page.goto('/rehearse/salary_negotiation')
  await chooseDemo(page)
  await page.getByRole('button', { name: 'Start simulation' }).click()
  await page.getByRole('button', { name: 'Delete' }).click({ timeout: 20_000 })
  const report = new URL(page.url()).pathname
  await page.getByRole('button', { name: 'Delete for good' }).click()

  await expect(page.getByRole('heading', { name: /dreading/ })).toBeVisible()
  await expect(page.locator(`a[href="${report}"]`)).toHaveCount(0)
  await page.goBack()
  await expect(page.getByText('This simulation does not exist.')).toBeVisible()
})

test('the privacy page can be read where a conversation is described', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('link', { name: 'Privacy' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Privacy' })).toBeVisible()
  await expectSoundPage(page)
})

test('stopping keeps the finished conversations', async ({ page }) => {
  await page.goto('/rehearse/layoff_notice')
  await chooseDemo(page)
  await page.getByRole('slider').press('End')
  await page.getByRole('button', { name: 'Start simulation' }).click()
  await page.getByRole('button', { name: 'Stop here' }).click()
  await expect(page.getByText(/stopped/i).first()).toBeVisible()
})

test('a hundred tries still fit in the panel', async ({ page }) => {
  await page.goto('/rehearse/salary_negotiation')
  await chooseDemo(page)
  await page.getByRole('slider', { name: 'Tries per approach' }).press('End')
  const rows = page.getByTestId('tries').locator('> div')
  await expect(rows.first().locator('span')).toHaveCount(100)
  const overflow = await rows.first().evaluate((row) => row.scrollWidth - row.clientWidth)
  expect(overflow).toBeLessThanOrEqual(0)
})

test('an impossible number blocks the start and says why', async ({ page }) => {
  await page.goto('/rehearse/salary_negotiation')
  await page.getByLabel('Current salary').fill('')
  await expect(page.getByRole('alert')).toContainText('current salary')
  await expect(page.getByRole('button', { name: 'Start simulation' })).toBeDisabled()
})

test('edit a scenario of your own, run it and see who turned up', async ({ page, request }) => {
  const id = await own(request)
  await page.goto('/')
  await expect(page.getByRole('form', { name: 'Describe your conversation' })).toBeVisible()
  await page.locator(`a[href="/scenarios/${id}"]`).click()

  const tom = page.getByRole('region', { name: 'Tom', exact: true })
  await expect(tom).toBeVisible()
  await expectSoundPage(page)
  await tom.getByLabel('What only Tom knows').fill('Be nice.')
  const reason = tom.getByLabel('Why Tom is against it at first')
  await reason.fill('')
  await expect(page.getByText(/they will agree to almost anything/)).toBeVisible()
  await reason.fill('He says the bills are too high.')
  await expect(page.getByText(/they will agree to almost anything/)).toBeHidden()
  await tom.getByRole('slider', { name: 'Tom, cold to warm, lowest' }).press('Home')
  await page.getByLabel('Name of approach 1').fill('Show the bills')
  await page.getByLabel('The least you would accept').fill('Tom agreed to pay half')
  await expect(page.getByRole('status').first()).toHaveText('Saved')
  await page.reload()
  await expect(page.getByLabel('The least you would accept')).toHaveValue('Tom agreed to pay half')
  await expect(page.getByLabel('Name of approach 1')).toHaveValue('Show the bills')

  await chooseDemo(page)
  await page.getByRole('button', { name: 'Start simulation' }).click()
  await page.getByRole('tab', { name: 'What may have mattered' }).click({ timeout: 20_000 })
  await expect(page.getByRole('heading', { name: 'Which Tom you met' })).toBeVisible()
  await expect(page.getByText('with a compromise you would accept').first()).toBeVisible()
  await expectSoundPage(page)
  await page.getByRole('link', { name: 'Edit and run again' }).click()
  await expect(page.getByLabel('Name of approach 1')).toHaveValue('Show the bills')
})

test('an edit is kept however fast you leave', async ({ page, request }) => {
  const id = await own(request)
  await page.goto(`/scenarios/${id}`)
  await goalOf(page).fill('Typed before a reload')
  await page.reload()
  await expect(goalOf(page)).toHaveValue('Typed before a reload')

  await goalOf(page).fill('Typed before following a link')
  await page.getByRole('link', { name: 'New simulation' }).click()
  await expect(page.getByRole('heading', { name: /dreading/ })).toBeVisible()
  await page.goBack()
  await expect(goalOf(page)).toHaveValue('Typed before following a link')

  await goalOf(page).fill('Typed before closing the tab')
  await page.close()
  await expect.poll(() => storedGoal(request, id)).toBe('Typed before closing the tab')
})

test('a simulation runs with what was typed last', async ({ page, request }) => {
  await page.goto(`/scenarios/${await own(request)}`)
  await chooseDemo(page)
  await page.route('**/api/scenarios/*', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500))
    await route.continue()
  })
  const sent = page.waitForRequest((sending) => sending.method() === 'PUT')
  await goalOf(page).fill('Typed just before the start')
  await sent
  await startButton(page).click()
  await page.waitForURL(/simulations/)
  const { scenario } = (await (
    await request.get(`/api${new URL(page.url()).pathname}`)
  ).json()) as SimulationDetail
  expect(scenario.outcomes[0]?.description).toBe('Typed just before the start')
})

test('a second tab follows the first instead of undoing it', async ({ page, request }) => {
  const id = await own(request)
  const second = await page.context().newPage()
  for (const tab of [page, second]) {
    await tab.goto(`/scenarios/${id}`)
    await expect(goalOf(tab)).toBeVisible()
  }
  await goalOf(page).fill('Written in the first tab')
  await expect(saveStatus(page)).toHaveText('Saved')

  // What the browser tells a tab when the user switches to it. Repeated, because what was
  // loaded within the last second counts as fresh.
  await expect(async () => {
    await second.evaluate(() =>
      document.dispatchEvent(new Event('visibilitychange', { bubbles: true })),
    )
    await expect(goalOf(second)).toHaveValue('Written in the first tab', { timeout: 500 })
  }).toPass({ timeout: 5000 })
  await second.getByLabel('Title').fill('Written in the second tab')
  await expect(second.getByRole('heading', { level: 1 })).toHaveText(/second tab/)
  await expect(saveStatus(second)).toHaveText('Saved')
  expect(await storedGoal(request, id)).toBe('Written in the first tab')
})

test('an edit is saved once the app answers again', async ({ page, request }) => {
  const id = await own(request)
  await page.goto(`/scenarios/${id}`)
  await page.route('**/api/scenarios/*', (route) => route.abort())
  await goalOf(page).fill('Typed while the app was away')
  await expect(page.getByRole('alert')).toContainText('not answering')

  const questions: string[] = []
  page.on('dialog', async (dialog) => {
    questions.push(dialog.message())
    await dialog.dismiss()
  })
  await page.getByRole('link', { name: 'New simulation' }).click()
  await expect.poll(() => questions.join()).toContain('Leave without saving')
  await expect(goalOf(page)).toHaveValue('Typed while the app was away')

  await page.unroute('**/api/scenarios/*')
  await expect(saveStatus(page)).toHaveText('Saved', { timeout: 10_000 })
  await expect(startButton(page)).toBeEnabled()
  expect(await storedGoal(request, id)).toBe('Typed while the app was away')
})

test('a name that is missing or taken is explained where it is typed', async ({ page, request }) => {
  await page.goto(`/scenarios/${await own(request)}`)
  const name = page.getByRole('region', { name: 'Tom', exact: true }).getByLabel('Name')
  await name.fill('')
  await expect(page.getByRole('alert')).toContainText('needs a name')
  await page.getByRole('region', { name: 'this person' }).getByLabel('Name').fill('alex')
  const second = page.getByRole('region', { name: 'alex', exact: true })
  await expect(second.getByText('two people are called Alex')).toBeVisible()
  await expect(startButton(page)).toBeDisabled()
  await second.getByLabel('Name').fill('Tomas')
  await expect(saveStatus(page)).toHaveText('Saved')

  // The new approach must not get the name of one that is still there.
  await page.getByRole('button', { name: 'Add an approach' }).click()
  await page.getByRole('button', { name: 'Remove Figures first' }).click()
  await page.getByRole('button', { name: 'Add an approach' }).click()
  await expect(page.getByLabel('Name of approach 3')).toHaveValue('Approach 4')
  await expect(saveStatus(page)).toHaveText('Saved')
})

test('approaches can be added and removed without losing your place', async ({ page, request }) => {
  await page.goto(`/scenarios/${await own(request)}`)
  const add = page.getByRole('button', { name: 'Add an approach' })
  for (const position of [3, 4]) {
    await add.press('Enter')
    await expect(page.getByLabel(`Name of approach ${position}`)).toBeFocused()
  }
  await expect(add).toBeHidden()
  await page.getByRole('button', { name: 'Remove Approach 4' }).press('Enter')
  await expect(add).toBeFocused()
})

test('deleting takes two separate clicks and leaves nothing behind', async ({ page, request }) => {
  const id = await own(request)
  await page.goto('/')
  await page.locator(`a[href="/scenarios/${id}"]`).click()
  await page.getByRole('button', { name: 'Delete' }).dblclick()
  await expect(page.getByRole('button', { name: 'Delete for good' })).toBeVisible()
  await goalOf(page).click()
  await expect(page.getByRole('button', { name: 'Delete', exact: true })).toBeVisible()

  await page.getByRole('button', { name: 'Delete' }).click()
  await page.getByRole('button', { name: 'Delete for good' }).click()
  await expect(page.getByRole('heading', { name: /dreading/ })).toBeVisible()
  await page.goBack()
  await expect(page.getByText('This scenario does not exist.')).toBeVisible()
})

test('asks what is missing, then shows what the draft had to guess', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Describe your own').fill('My flatmate owes me money.')
  await chooseDemo(page)
  await page.getByRole('button', { name: 'Continue' }).click()
  await expect(page.getByRole('group', { name: 'A few questions first' })).toBeVisible()
  await expectSoundPage(page)
  await page.getByLabel('What has Tom said').fill('It was too much.')
  await page.getByRole('button', { name: 'Draft it' }).click()

  await expect(page).toHaveURL(/\/scenarios\//)
  const tom = page.getByRole('region', { name: 'Tom', exact: true })
  const guess = tom.getByText('you did not say what might worry Tom')
  await expect(guess).toBeVisible()
  await expectSoundPage(page)
  await tom.getByLabel('What is really behind it').fill('Tom lost his job in autumn.')
  await expect(guess).toBeHidden()
  await expect(page.getByRole('combobox', { name: 'Model' })).toHaveText('Demo')

  await page.goto('/')
  await expect(page.getByLabel('Describe your own')).toHaveValue('')
  await expect(page.getByRole('button', { name: 'Continue' })).toBeVisible()
})

test('what you typed waits for you, and a late draft does not pull you away', async ({ page }) => {
  await page.goto('/')
  const box = page.getByLabel('Describe your own')
  await box.fill('My flatmate owes me money.')
  await chooseDemo(page)
  await page.getByRole('button', { name: 'Continue' }).click()
  await page.getByLabel('What has Tom said').fill('It was too much.')
  await page.route('**/api/scenarios', async (route) => {
    if (route.request().method() === 'POST') await new Promise((done) => setTimeout(done, 1500))
    await route.continue()
  })
  const drafted = page.waitForResponse((response) => response.request().method() === 'POST')
  await page.getByRole('button', { name: 'Draft it' }).click()
  await page.getByRole('main').getByRole('link', { name: /Ask for a raise, with/ }).click()
  await page.getByLabel('Current salary').fill('81234')
  await page.goBack()
  await expect(box).toHaveValue('My flatmate owes me money.')
  await expect(page.getByLabel('What has Tom said')).toHaveValue('It was too much.')
  await page.goForward()
  await expect(page.getByLabel('Current salary')).toHaveValue('81234')
  await drafted
  await page.waitForTimeout(500)
  expect(page.url()).toContain('/rehearse/salary_negotiation')
})

test('long words and many people fit on a small phone', async ({ page, request }) => {
  await page.setViewportSize({ width: 320, height: 640 })
  const word = 'Donaudampfschifffahrtselektrizitätenhauptbetriebswerk'
  const id = await own(request, (scenario) => ({
    ...scenario,
    title: word,
    strategies: scenario.strategies.map((s, i) => ({ ...s, name: `${word}${i}` })),
    counterparts: [word, 'Grandmother', 'Christopher'].flatMap((name) =>
      scenario.counterparts.map((person) => ({ ...person, name })),
    ),
  }))
  for (const path of ['/', `/scenarios/${id}`]) {
    await page.goto(path)
    await expect(page.getByRole('heading', { level: 1 })).toBeAttached()
    await expectSoundPage(page)
  }
})

test('high contrast mode still shows the focus and the chosen tab', async ({ page, request }) => {
  await page.emulateMedia({ forcedColors: 'active' })
  await page.goto(`/scenarios/${await own(request)}`)
  await chooseDemo(page)
  for (const name of ['Tom, cold to warm, lowest', 'Tries per approach']) {
    const thumb = page.getByRole('slider', { name })
    await thumb.press('Shift')
    await expect(thumb).toHaveCSS('outline-style', 'solid')
  }
  await startButton(page).click()
  const chosen = page.getByRole('tab', { name: 'How they ended' })
  await expect(chosen).toBeVisible({ timeout: 20_000 })
  const border = (tab: Locator) => tab.evaluate((e) => getComputedStyle(e).borderBottomColor)
  expect(await border(chosen)).not.toBe(await border(page.getByRole('tab').last()))
})

for (const template of TEMPLATES) {
  test(`the ${template} brief is accessible`, async ({ page }) => {
    await page.goto(`/rehearse/${template}`)
    await expect(page.getByRole('button', { name: 'Start simulation' })).toBeVisible()
    await expectSoundPage(page)
  })
}
