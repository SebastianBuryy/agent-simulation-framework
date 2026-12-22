import { Car, HandCoins, MessagesSquare, Presentation, UserRoundMinus } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

const ICONS: Record<string, LucideIcon> = {
  salary_negotiation: HandCoins,
  layoff_notice: UserRoundMinus,
  investor_pitch: Presentation,
  parent_driving: Car,
}

export function ScenarioIcon({ id, className }: { id: string; className: string }) {
  const Icon = ICONS[id] ?? MessagesSquare
  return <Icon className={className} aria-hidden="true" />
}
