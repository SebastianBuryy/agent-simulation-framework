/** The line each scenario opens on: the sentence the user is dreading. */
const LINES: Record<string, string> = {
  salary_negotiation: 'I’d like to talk about my salary.',
  layoff_notice: 'Your job is being cut.',
  investor_pitch: 'We’re raising 1.5 million, and here’s why.',
  parent_driving: 'Dad, I don’t think you should be driving.',
}

const ORDER = Object.keys(LINES)

/** Returns the scenario's dreaded line, or its title for scenarios without one. */
export function lineFor(templateId: string, title: string): string {
  return LINES[templateId] ?? title
}

/** Orders scenarios for the home page, with unknown ones last. */
export function bySceneOrder(a: { id: string }, b: { id: string }): number {
  const rank = (id: string) => (ORDER.includes(id) ? ORDER.indexOf(id) : ORDER.length)
  return rank(a.id) - rank(b.id)
}
