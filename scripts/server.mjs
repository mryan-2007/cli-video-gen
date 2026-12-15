import { createServer } from 'node:http'
import { createReadStream } from 'node:fs'
import { stat } from 'node:fs/promises'
import { resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { ambienceWav } from './ambience.mjs'
import { InvalidFrame } from './frame-stream.mjs'

export const ROOT = fileURLToPath(new URL('../', import.meta.url))
const types = { html: 'text/html; charset=utf-8', css: 'text/css', js: 'text/javascript', svg: 'image/svg+xml', wav: 'audio/wav', mp3: 'audio/mpeg', json: 'application/json; charset=utf-8' }

function rangeOf(header, size) {
  if (!header) return [0, size - 1]
  const match = /^bytes=(\d*)-(\d*)$/.exec(header)
  if (!match || (!match[1] && !match[2])) return null
  const start = match[1] ? Number(match[1]) : Math.max(0, size - Number(match[2]))
  const end = match[1] && match[2] ? Math.min(Number(match[2]), size - 1) : size - 1
  if (start > end || start >= size) return null
  return [start, end]
}

export async function startServer(port = 0, ingest = null) {
  let ambience
  const server = createServer(async (req, res) => {
    try {
      const pathname = new URL(req.url, 'http://localhost').pathname
      if (req.method === 'POST' && ingest) {
        const frame = /^\d+$/.test(req.headers['x-frame'] ?? '') ? Number(req.headers['x-frame']) : -1
        if (pathname === ingest.route) {
          await ingest.accept(req, frame)
          return res.writeHead(204).end()
        }
      }
      if (req.method !== 'GET' && req.method !== 'HEAD') return res.writeHead(405).end()
      const path = pathname === '/' ? '/index.html' : pathname
      const generated = path === '/audio/ambience.wav'
      const allowed = /^\/(?:index\.html|narration-timed\.json|src\/[\w/-]+\.(?:js|css)|assets\/(?:ornament\.svg|narration\.(?:wav|mp3)|narration-timing\.json))$/
      if (!generated && !allowed.test(path)) return res.writeHead(404).end()
      const file = resolve(ROOT, '.' + path)
      if (generated) ambience ??= ambienceWav()
      const size = generated ? ambience.length : (await stat(file)).size
      const contentType = types[path.split('.').at(-1)]
      if (size === 0) return res.writeHead(200, { 'Content-Type': contentType, 'Content-Length': 0 }).end()

      const range = rangeOf(req.headers.range, size)
      if (!range) return res.writeHead(416, { 'Content-Range': `bytes */${size}` }).end()
      const [start, end] = range
      const partial = Boolean(req.headers.range)
      res.writeHead(partial ? 206 : 200, {
        'Content-Type': contentType, 'Content-Length': end - start + 1, 'Accept-Ranges': 'bytes',
        ...(partial && { 'Content-Range': `bytes ${start}-${end}/${size}` })
      })
      if (req.method === 'HEAD') return res.end()
      if (generated) return res.end(ambience.subarray(start, end + 1))
      const stream = createReadStream(file, { start, end })
      res.on('close', () => stream.destroy())
      stream.on('error', error => res.destroy(error))
      stream.pipe(res)
    } catch (error) {
      if (error instanceof InvalidFrame) return res.writeHead(400).end(error.message)
      if (error.code !== 'ENOENT') console.error(error)
      if (!res.headersSent) res.writeHead(error.code === 'ENOENT' ? 404 : 500)
      res.end()
    }
  })

  await new Promise((ready, reject) => {
    server.once('error', reject)
    server.listen(port, '127.0.0.1', ready)
  })
  return {
    url: `http://127.0.0.1:${server.address().port}`,
    close: () => new Promise((ready, reject) => server.close(error => error ? reject(error) : ready()))
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const port = process.argv[2] === undefined ? 4173 : Number(process.argv[2])
  const server = await startServer(port)
  console.log(`Open ${server.url} on this device.`)
}
