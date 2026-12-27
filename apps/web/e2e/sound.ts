import AxeBuilder from '@axe-core/playwright'
import { expect, type Page } from '@playwright/test'

/** Fails on accessibility violations and on content wider than the screen. */
export async function expectSoundPage(page: Page, { except }: { except?: string } = {}) {
  const checker = new AxeBuilder({ page })
  const { violations } = await (except ? checker.exclude(except) : checker).analyze()
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.html).join(' ')}`)).toEqual([])
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
  expect(overflow).toBeLessThanOrEqual(0)
}
