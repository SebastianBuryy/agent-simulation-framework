import type { Estimate } from '../../api/generated/types.gen'
import { duration, money } from '../../lib/format'

/** Where a run on a priced model stops by itself. */
export const DEFAULT_CAP_USD = 1

/** What starting a run will take. Empty until the estimate is there. */
export function RunFacts({ term, estimate }: { term: string; estimate: Estimate | undefined }) {
  return (
    <dl className="space-y-2 rounded-xl bg-sunken p-4 text-sm">
      <Fact term={term} value={estimate ? String(estimate.runs) : ''} />
      <Fact term="Time" value={estimate ? sentence(duration(estimate.seconds)) : ''} />
      <Fact term="Cost" value={estimate ? cost(estimate) : ''} />
    </dl>
  )
}

function Fact({ term, value }: { term: string; value: string }) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="text-muted">{term}</dt>
      <dd className="text-right font-medium">{value}</dd>
    </div>
  )
}

function cost({ cost_usd: usd }: Estimate): string {
  if (usd === null) return 'Unknown'
  return usd > 0 ? `${money(usd)}, stops at ${money(DEFAULT_CAP_USD)}` : 'Free'
}

function sentence(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1)
}
