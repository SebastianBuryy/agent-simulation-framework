import { Link } from '@tanstack/react-router'
import type { ReactNode } from 'react'
import { buttonClass } from './Controls'

/** The main column. All pages share its width and margins. */
export function Page({ children }: { children: ReactNode }) {
  return <main className="mx-auto w-full max-w-[90rem] px-5 py-8 sm:px-8 lg:px-10">{children}</main>
}

/** A full page for something that went wrong, with a way out. */
export function Notice({ title, detail }: { title: string; detail: string }) {
  return (
    <Page>
      <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
      <p className="mt-3 max-w-[60ch] text-muted">{detail}</p>
      <Link to="/" className={`${buttonClass('primary')} mt-6`}>
        Choose a scenario
      </Link>
    </Page>
  )
}

export function Loading() {
  return (
    <Page>
      <p role="status" className="text-muted opacity-0 [animation:appear_300ms_400ms_forwards]">
        Loading
      </p>
    </Page>
  )
}
