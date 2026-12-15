import { ellipse, shape } from '../engine/draw.js'
import { fract, rng, smooth, TAU } from '../engine/math.js'

function field(seed, count) {
  const next = rng(seed)
  return Array.from({ length: count }, () => [next(), next(), next(), next()])
}

const moteField = field(3411, 88)
const rainField = field(4517, 225)
const splashField = field(46, 29)
const scraps = field(742, 45)

export function dust(ctx, t, alpha = 1, width = 540) {
  ctx.save()
  ctx.globalAlpha *= alpha
  for (const [x, y, v, p] of moteField) {
    const px = fract(x + t * (0.013 + v * 0.022)) * width
    const vertical = fract(y - t * (0.007 + v * 0.009))
    const py = vertical * 925 - 20 + Math.sin(t * 1.65 + p * TAU) * 10
    const visible = smooth(0, 0.08, vertical) * smooth(1, 0.91, vertical)
    ellipse(ctx, px, py, 0.5 + p * 1.8, 0.45 + p * 1.05, `rgba(255,223,155,${visible * (0.1 + p * p * 0.39)})`)
  }
  ctx.restore()
}

export function rain(ctx, t, foreground = false, intensity = 1) {
  ctx.save()
  ctx.globalAlpha *= intensity
  const depth = foreground ? 1 : 0.57
  ctx.beginPath()
  for (const [x, y, v, p] of rainField) {
    if (foreground ? p < 0.62 : p >= 0.62) continue
    const px = fract(x - t * (0.08 + v * 0.08) * depth) * 600 - 25
    const py = fract(y + t * (0.51 + v * 0.64) * depth) * 1020 - 35
    ctx.moveTo(px, py)
    ctx.lineTo(px - (2 + v * 9) * depth, py + (12 + v * 29) * depth)
  }
  ctx.strokeStyle = foreground ? '#dbf4fc45' : '#a3d0d348'
  ctx.lineWidth = foreground ? 1 : 0.66
  ctx.stroke()
  ctx.restore()
}

export function puddleRipples(ctx, t, intensity) {
  ctx.save()
  for (const [x, y, speed, p] of splashField) {
    const phase = fract(p + t * (1 + speed * 1.8))
    ctx.beginPath()
    ctx.ellipse(40 + x * 465, 698 + y * 230, 1 + phase * (4 + y * 8), 0.45 + phase * (1 + y * 2.5), 0, 0, TAU)
    ctx.globalAlpha = intensity * (1 - phase) * smooth(0, 0.13, phase) * 0.41
    ctx.lineWidth = 0.75
    ctx.strokeStyle = '#b9dbd9'
    ctx.stroke()
  }
  ctx.restore()
}

export function paper(ctx, t, x, y, { opacity = 1, count = 45, spread = 1 } = {}) {
  ctx.save()
  for (let i = 0; i < count; i++) {
    const [u, v, w, p] = scraps[i]
    const age = fract(u + t * (0.38 + v * 0.14))
    const wave = Math.sin(t * 4 + p * TAU) * 17
    ctx.save()
    ctx.translate(x - age * (44 + u * 155) * spread, y + (wave + (v - 0.5) * age * 156) * spread)
    ctx.rotate(t * (2 + v * 6) + p * TAU)
    ctx.scale((0.22 + u * 0.75) * Math.cos(t * 6 + w * TAU), 0.25 + p * 0.9)
    ctx.globalAlpha *= opacity * Math.sin(age * Math.PI) * (0.6 + p * 0.4)
    shape(ctx, 'M-9 -5L6 -7 10 5 0 4-7 7Z', i % 3 === 0 ? '#f7dfad' : '#fff1cd', '#aa8363', 0.6)
    shape(ctx, 'M0 -5L0 4M-6 -1L-2 -2', null, '#ac8568', 0.65)
    ctx.restore()
  }
  ctx.restore()
}
