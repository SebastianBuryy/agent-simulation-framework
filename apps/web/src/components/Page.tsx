import { Link } from '@tanstack/react-router'
import { useEffect, useRef, type ReactNode } from 'react'
import { buttonClass } from './Controls'

/** The main column. All pages share its width and margins, and are titled after their heading. */
export function Page({ scene, children }: { scene?: string; children: ReactNode }) {
  const main = useRef<HTMLElement>(null)
  useEffect(() => {
    const heading = main.current?.querySelector('h1')?.textContent
    if (heading) document.title = `${heading} | convosim`
  })
  return (
    <main
      ref={main}
      data-scene={scene}
      className="mx-auto w-full max-w-[96rem] px-5 pt-2 pb-16 sm:px-8 lg:px-12"
    >
      {children}
    </main>
  )
}

/** The head of a page, in the scenario's colour. */
export function Banner({
  title,
  isCompact = false,
  aside,
  children,
}: {
  title: string
  isCompact?: boolean
  aside?: ReactNode
  children?: ReactNode
}) {
  const size = isCompact
    ? 'text-[clamp(2rem,3.2vw,3.25rem)]'
    : 'text-[clamp(2.75rem,6vw,6rem)] max-w-[18ch]'
  return (
    <header className="scene flex flex-wrap items-end justify-between gap-x-12 gap-y-6 rounded-[1.75rem] px-6 py-7 sm:px-10 sm:py-9">
      <div className="min-w-0">
        <h1 className={`voice ${size}`}>{title}</h1>
        {children}
      </div>
      {aside}
    </header>
  )
}

/** A full page for something that went wrong, with a way out. */
export function Notice({ title, detail }: { title: string; detail: string }) {
  return (
    <Page>
      <h1 className="voice text-5xl">{title}</h1>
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
