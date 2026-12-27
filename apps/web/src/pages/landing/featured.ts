import { queries } from '../../api/client'

/** The conversation that the front page plays. When the demo is saved again, choose a new one. */
const TEMPLATE = 'friend_loan'
const RUN = 'make-it-easy-to-pay-013'

export const featured = {
  template: TEMPLATE,
  run: RUN,
  /** How the report would put a goal that was met. */
  reached: 'ended with a plan for all 600 pounds',
  simulation: queries.simulation(TEMPLATE),
  conversation: queries.run(TEMPLATE, RUN),
}

/**
 * What each message by the user's side did for the other person, as read by the model and added
 * up by the engine (`Belief`). This Leo is open-minded, and three points win him over.
 */
export const LEDGER = {
  needed: 3,
  messages: [
    { turn: 0, effect: 'Nothing in it eases his mind yet.', points: 0 },
    { turn: 2, effect: 'She takes in his reason and has an answer to it.', points: 2 },
    { turn: 4, effect: 'She takes in his worry and makes it smaller.', points: 4 },
  ],
}
