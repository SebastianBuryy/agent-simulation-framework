import type { RunSummary } from '../api/generated/types.gen'

export type Result = 'met' | 'compromise' | 'missed' | 'unscored'

export const RESULT_NAME: Record<Result, string> = {
  met: 'Goal met',
  compromise: 'Compromise',
  missed: 'Not met',
  unscored: 'Not scored',
}

/** A compromise missed the goal, but is something you said you would accept. */
export function resultOf({
  success,
  compromise,
  status,
}: Pick<RunSummary, 'success' | 'compromise' | 'status'>): Result {
  if (success === null || status !== 'completed') return 'unscored'
  if (success) return 'met'
  return compromise ? 'compromise' : 'missed'
}
