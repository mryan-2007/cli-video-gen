import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import test from 'node:test'
import { createFilm } from '../../src/engine/film.js'

let identifier = 0
class Context {
  constructor() { this.reset() }

  reset() {
    this.stack = []
    this.state = { globalAlpha: 1, font: '10px sans-serif' }
    this.hash = createHash('sha256')
  }

  trace(method, ...args) {
    assert(args.every(value => typeof value !== 'number' || Number.isFinite(value)), `Nonfinite canvas coordinate in ${method}`)
    this.hash.update(JSON.stringify([method, args]))
  }

  save() { this.stack.push({ ...this.state }); this.trace('save') }
  restore() { assert(this.stack.length); this.state = this.stack.pop(); this.trace('restore') }
  measureText(text) { return { width: [...text].length * 12 } }
  createPattern() { return 'grain' }
  createImageData(w, h) { return { data: new Uint8ClampedArray(w * h * 4) } }
  putImageData() {}
  createLinearGradient(...a) { return this.gradient('linear', a) }
  createRadialGradient(...a) { return this.gradient('radial', a) }
  gradient(name, a) {
    this.trace(name, ...a)
    return { addColorStop: (...stop) => this.trace('stop', ...stop) }
  }

  digest() { assert.equal(this.stack.length, 0); return this.hash.digest('hex') }
}

for (const key of ['globalAlpha', 'globalCompositeOperation', 'fillStyle', 'strokeStyle', 'lineWidth', 'lineCap', 'font', 'textAlign', 'textBaseline']) {
  Object.defineProperty(Context.prototype, key, {
    set(value) { this.state[key] = value; this.trace(key, value) },
    get() { return this.state[key] }
  })
}

for (const name of ['beginPath', 'setTransform', 'rotate', 'translate', 'scale', 'closePath', 'ellipse', 'roundRect', 'lineTo', 'rect', 'arc', 'moveTo', 'quadraticCurveTo', 'fillText', 'fill', 'stroke', 'fillRect', 'clip']) {
  Context.prototype[name] = function (...args) { this.trace(name, ...args) }
}
Context.prototype.drawImage = function (image, ...args) { this.trace('drawImage', image.id, ...args) }

class Canvas {
  constructor(width, height) {
    Object.assign(this, { width, height, id: ++identifier, context: new Context() })
  }
  getContext() { return this.context }
}

test('all shots paint with balanced Canvas state and stable timestamp replay', async () => {
  globalThis.document = { fonts: { ready: Promise.resolve() }, createElement: () => new Canvas() }
  globalThis.Image = class { async decode() {} }
  globalThis.Path2D = class { constructor(path) { this.path = path } }

  for (const scale of [1, 2]) {
    const film = new Canvas(540 * scale, 960 * scale)
    const { renderFrame } = await createFilm(film)
    const times = [0, 1.24, 4.33, 6.95, 7.0, 7.55, 10.8, 11, 12, 13, 14, 14.5, 15, 15.8, 16.1, 17, 19, 22.95, 23.0, 23.4, 27.61, 29.15, 30.97, 31.38, 32.1, 36.33, 39.99]
    const trace = time => {
      film.context.reset()
      renderFrame(time)
      return film.context.digest()
    }
    const results = new Map(times.map(time => [time, trace(time)]))
    assert.equal(new Set(results.values()).size, times.length)
    for (const time of times.reverse()) assert.equal(trace(time), results.get(time))
    assert.throws(() => renderFrame(NaN), /finite timestamp/)
  }
})
