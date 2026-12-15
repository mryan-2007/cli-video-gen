import { createServer } from 'node:http'
import { createReadStream } from 'node:fs'
import { stat } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../', import.meta.url))
const types = {
  html: 'text/html; charset=utf-8',
  css: 'text/css; charset=utf-8',
  js: 'text/javascript; charset=utf-8',
  json: 'application/json; charset=utf-8',
  jpg: 'image/jpeg',
  mp4: 'video/mp4',
  srt: 'text/plain; charset=utf-8',
}

function rangeOf(header, size) {
  if (!header) return [0, size - 1]
  const hit = /^bytes=(\d*)-(\d*)$/.exec(header)
  if (!hit || (!hit[1] && !hit[2])) return null
  const start = hit[1] ? Number(hit[1]) : Math.max(0, size - Number(hit[2]))
  const end = hit[1] && hit[2] ? Math.min(size - 1, Number(hit[2])) : size - 1
  return start <= end && start < size ? [start, end] : null
}

createServer(async (request, response) => {
  if (!['GET', 'HEAD'].includes(request.method)) return response.writeHead(405).end()
  const path = new URL(request.url, 'http://localhost').pathname.replace(/^\/$/, '/index.html')
  const allowed = /^\/(?:index\.html|src\/preview\.(?:css|js)|src\/scenes\/timeline\.json|assets\/generated\/plates\/valley\.jpg|output\/unsouled-the-first-ceremony(?:-preview)?\.(?:mp4|srt))$/
  if (!allowed.test(path)) return response.writeHead(404).end()
  const file = join(root, path)
  try {
    const { size } = await stat(file)
    const range = rangeOf(request.headers.range, size)
    if (!range) return response.writeHead(416, { 'Content-Range': `bytes */${size}` }).end()
    const [start, end] = range
    const partial = Boolean(request.headers.range)
    response.writeHead(partial ? 206 : 200, {
      'Content-Type': types[path.split('.').at(-1)],
      'Accept-Ranges': 'bytes',
      'Content-Length': end - start + 1,
      ...(partial && { 'Content-Range': `bytes ${start}-${end}/${size}` }),
    })
    if (request.method === 'HEAD') return response.end()
    const stream = createReadStream(file, { start, end })
    response.on('close', () => stream.destroy())
    stream.on('error', error => response.destroy(error))
    stream.pipe(response)
  } catch (error) {
    if (response.headersSent) return response.destroy(error)
    if (error.code !== 'ENOENT') console.error(error)
    response.writeHead(error.code === 'ENOENT' ? 404 : 500).end()
  }
}).listen(Number(process.argv[2] ?? 4173), '127.0.0.1', function () {
  console.log(`Preview at http://127.0.0.1:${this.address().port}`)
})
