import { afterEach, expect, it, vi } from 'vitest'
import { savedFetch } from './saved'

afterEach(() => {
  vi.unstubAllGlobals()
})

function files(saved: Record<string, unknown>) {
  const read = vi.fn((path: string) =>
    Promise.resolve(
      path in saved ? Response.json(saved[path]) : new Response('<!doctype html>', { status: 404 }),
    ),
  )
  vi.stubGlobal('fetch', read)
  return read
}

it('answers a request from the file saved for it', async () => {
  files({ '/api/simulations/friend_loan.json': { id: 'friend_loan' } })
  const answer = await savedFetch('http://localhost/api/simulations/friend_loan')
  expect(await answer.json()).toEqual({ id: 'friend_loan' })
})

it('says so when something was not saved, in the words of the API', async () => {
  files({})
  const answer = await savedFetch('http://localhost/api/simulations/unknown')
  expect(answer.status).toBe(404)
  expect(await answer.json()).toEqual({ detail: 'This is not part of the demo.' })
})

it('does not take the page of the app for an answer', async () => {
  const page = new Response('<!doctype html>', { headers: { 'content-type': 'text/html' } })
  vi.stubGlobal('fetch', () => Promise.resolve(page))
  expect((await savedFetch('http://localhost/api/simulations/unknown')).status).toBe(404)
})

it('changes nothing', async () => {
  const read = files({ '/api/simulations.json': [] })
  const answer = await savedFetch('http://localhost/api/simulations', { method: 'POST' })
  expect(answer.status).toBe(404)
  expect(read).not.toHaveBeenCalled()
})
