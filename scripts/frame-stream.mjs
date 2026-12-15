import { randomUUID } from 'node:crypto'

export class InvalidFrame extends Error {}

export function frameReceiver(width, height) {
  let next = 0
  let busy = false
  let stream
  const bytes = width * height * 4
  return {
    route: '/render-frames/' + randomUUID(),
    connect: input => { stream = input },
    get count() { return next },
    async accept(req, frame) {
      if (frame !== next || busy || !stream || Number(req.headers['content-length']) !== bytes) {
        throw new InvalidFrame(`Invalid frame ${frame}, expected ${next} with ${bytes} RGBA bytes.`)
      }
      busy = true
      try {
        const data = Buffer.allocUnsafe(bytes)
        let offset = 0
        for await (const chunk of req) {
          if (offset + chunk.length > bytes) throw new InvalidFrame(`Frame ${frame} has extra bytes.`)
          chunk.copy(data, offset)
          offset += chunk.length
        }
        if (offset !== bytes) throw new InvalidFrame(`Frame ${frame} is truncated.`)
        await new Promise((resolve, reject) => stream.write(data, error => error ? reject(error) : resolve()))
        next++
      } finally {
        busy = false
      }
    }
  }
}
