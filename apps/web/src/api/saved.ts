/**
 * Answers a request to the API from the files that come with the demo. The answer to
 * `/api/templates` is in `api/templates.json`, wherever the demo is hosted.
 */
export async function savedFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const request = new Request(input, init)
  if (request.method === 'GET') {
    const { pathname } = new URL(request.url)
    const saved = await fetch(`${import.meta.env.BASE_URL}${pathname.slice(1)}.json`)
    // Some file servers answer an unknown path with the page of the app and call it found.
    const isData = saved.headers.get('content-type')?.includes('json')
    if (saved.ok && isData) return saved
  }
  return Response.json({ detail: 'This is not part of the demo.' }, { status: 404 })
}
