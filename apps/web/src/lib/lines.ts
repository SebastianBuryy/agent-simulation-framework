/** The sentence each scenario opens on: the one the user is dreading. */
const LINES: Record<string, string> = {
  salary_negotiation: 'I’d like to talk about my salary.',
  friend_loan: 'About the money I lent you.',
  rent_increase: 'I can’t agree to the new rent.',
  parent_driving: 'Dad, I don’t think you should be driving.',
  layoff_notice: 'Your job is being cut.',
  investor_pitch: 'We’re raising 1.5 million, and here’s why.',
}

const ORDER = Object.keys(LINES)

/** The scenario's dreaded line in quotes, or its title if it has none. */
export function lineFor(templateId: string, title: string): string {
  const line = LINES[templateId]
  return line ? `“${line}”` : title
}

/** Orders scenarios for the home page, with unknown ones last. */
export function byOrder(a: { id: string }, b: { id: string }): number {
  const rank = (id: string) => (ORDER.includes(id) ? ORDER.indexOf(id) : ORDER.length)
  return rank(a.id) - rank(b.id)
}
