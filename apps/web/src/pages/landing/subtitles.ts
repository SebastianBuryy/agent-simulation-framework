import type { Message } from './night'

/** One line on the screen. `end` is how much of the whole conversation has been said after it. */
export type Subtitle = { message: number; text: string; end: number }

const LONGEST = 120

/** How much worse it is to cut after a comma or a word than after a sentence, in characters. */
const COSTS = [
  { ending: /[.?!…]$/, cost: 0 },
  { ending: /[,;—]$/, cost: 20 },
  { ending: /$/, cost: 60 },
]

/** Cuts a message into lines of about the same length, after a sentence or a comma if it can. */
function cut(text: string): string[] {
  if (text.length <= LONGEST) return [text]
  const wanted = text.length / Math.ceil(text.length / LONGEST)
  const cuts = [...text.matchAll(/\s+/g)]
    .map(({ index }) => index)
    .filter((index) => index <= LONGEST)
    .map((index) => {
      const ending = COSTS.find((kind) => kind.ending.test(text.slice(0, index)))
      return { index, cost: Math.abs(index - wanted) + (ending?.cost ?? 0) }
    })
  const { index } = cuts.sort((a, b) => a.cost - b.cost)[0] ?? { index: LONGEST }
  return [text.slice(0, index), ...cut(text.slice(index).trimStart())]
}

/** Every message takes the same part of the string, however long it is. */
export function subtitles(messages: Message[]): Subtitle[] {
  return messages.flatMap(({ text }, message) => {
    let said = 0
    const lines = cut(text)
    const total = lines.join('').length
    return lines.map((line) => {
      said += line.length
      return { message, text: line, end: (message + said / total) / messages.length }
    })
  })
}
