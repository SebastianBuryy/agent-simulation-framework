import { Link } from '@tanstack/react-router'
import { Masthead } from './Masthead'

/** A full page for something that went wrong, with a way out. */
export function Notice({ title, detail }: { title: string; detail: string }) {
  return (
    <>
      <Masthead />
      <main className="page py-[12vh]">
        <h1 className="voice max-w-[14ch] text-6xl sm:text-8xl">{title}</h1>
        <p className="mt-8 max-w-[48ch] text-xl">{detail}</p>
        <Link to="/" className="quiet-link mt-8 inline-block text-xl font-semibold">
          Choose a conversation
        </Link>
      </main>
    </>
  )
}

export function Loading() {
  return (
    <p role="status" className="page py-24 text-xl opacity-0 [animation:appear_300ms_400ms_forwards]">
      Loading
    </p>
  )
}
