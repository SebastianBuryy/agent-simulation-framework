import { Link, Outlet } from '@tanstack/react-router'
import { Tooltip } from 'radix-ui'
import { buttonClass } from './Controls'

export function Shell() {
  return (
    <Tooltip.Provider delayDuration={80}>
      <header className="mx-auto flex w-full max-w-[96rem] items-center justify-between gap-4 px-5 py-4 sm:px-8 lg:px-12">
        <Link to="/" className="flex items-center gap-2.5 rounded-lg">
          <Logo />
          <span className="text-lg font-bold tracking-tight [font-stretch:112%]">convosim</span>
        </Link>
        <nav aria-label="Main" className="flex items-center gap-2 text-sm font-medium">
          <Link
            to="/"
            hash="past"
            className="rounded-xl px-3 py-2.5 transition-colors hover:bg-line/60 max-sm:hidden"
          >
            Past simulations
          </Link>
          <Link to="/" className={buttonClass('primary')}>
            New simulation
          </Link>
        </nav>
      </header>
      <Outlet />
    </Tooltip.Provider>
  )
}

/** A conversation figure in miniature. */
function Logo() {
  return (
    <svg viewBox="0 0 32 32" className="size-8" aria-hidden="true">
      <rect width="32" height="32" rx="9" fill="#1b1d33" />
      <path d="M16 8H9.500a2 2 0 0 0 0 4H16zM16 20H11.500a2 2 0 0 0 0 4H16z" fill="white" />
      <path d="M16 14h7a2 2 0 0 1 0 4h-7z" fill="#aab5f7" />
    </svg>
  )
}
