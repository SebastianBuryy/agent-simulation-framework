import { Link } from '@tanstack/react-router'
import type { ReactNode } from 'react'

export function Masthead({ children }: { children?: ReactNode }) {
  return (
    <header className="page flex items-baseline justify-between gap-6 py-5">
      <Link to="/" className="text-lg font-bold tracking-tight [font-stretch:115%]">
        convosim
      </Link>
      <nav className="flex items-baseline gap-6 text-base">{children}</nav>
    </header>
  )
}
