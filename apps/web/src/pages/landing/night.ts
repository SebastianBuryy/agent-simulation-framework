import saved from './night.json'

export type Ending = 'full_plan' | 'first_payment' | 'nothing_agreed'

/** One simulated conversation, as one string of light. */
export type NightRun = {
  id: string
  /** Index into `approaches`. */
  approach: number
  ending: Ending
  /** Characters in each message. Mia's count up and Leo's count down. */
  swings: number[]
  /** What Leo said when it mattered most. */
  quote: string
  /** How long it took to play and to judge. */
  seconds: number
}

export type Message = { speaker: string; text: string }
export type Result = { name: string; met: number; of: number }

/** What the front page shows. `demo/night.ts` writes it from the saved simulations. */
export type Night = {
  simulation: string
  played: string
  messages: Message[]
  messagesInTotal: number
  approaches: Result[]
  runs: NightRun[]
  seconds: number
  costUsd: number
  calls: number
  tokens: number
  worries: { promises: number; money: number }
  plan: { opening: string; promises: string; money: string }
  scenarios: { id: string; line: string; best: Result }[]
}

export const night = saved as Night

export const ENDINGS: Record<Ending, string> = {
  full_plan: 'A plan for all 600',
  first_payment: 'Only a first payment',
  nothing_agreed: 'Nothing agreed',
}
