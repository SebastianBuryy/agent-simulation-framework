// Serves the built demo the way GitHub Pages does: files, and 404.html for any other path.
// Usage: node demo/serve.mjs [port]
import { createReadStream, existsSync, statSync } from 'node:fs'
import { createServer } from 'node:http'
import { extname, join, normalize } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = fileURLToPath(new URL('../dist-demo/', import.meta.url))
const TYPES = {
  '.css': 'text/css',
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript',
  '.json': 'application/json',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
}
const port = Number(process.argv[2] ?? 4173)

createServer((request, response) => {
  const { pathname } = new URL(request.url ?? '/', 'http://localhost')
  const asked = join(ROOT, normalize(decodeURIComponent(pathname)))
  const file = pathname.endsWith('/') ? join(asked, 'index.html') : asked
  const isFound = file.startsWith(ROOT) && existsSync(file) && statSync(file).isFile()
  const sent = isFound ? file : join(ROOT, '404.html')
  response.writeHead(isFound ? 200 : 404, {
    'content-type': TYPES[extname(sent)] ?? 'application/octet-stream',
  })
  createReadStream(sent).pipe(response)
}).listen(port, '127.0.0.1', () => {
  console.log(`The demo is at http://localhost:${port}`)
})
