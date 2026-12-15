import { drawPlate, glow, gradient, plate } from '../engine/draw.js'
import { smooth, TAU } from '../engine/math.js'
import { dust } from '../effects/particles.js'
import { quotation } from '../engine/text.js'

function rosette(ctx, x, y, radius, time) {
  ctx.save()
  ctx.translate(x, y)
  ctx.rotate(time * 0.035)
  for (let ring = 0; ring < 5; ring++) {
    ctx.beginPath()
    for (let i = 0; i <= 32; i++) {
      const a = i * TAU / 32 + ring * TAU / 64
      const r = radius * (1 - ring * 0.14) * [1, 0.71, 0.87, 0.71][i % 4]
      if (i === 0) ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r)
      else ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r)
    }
    ctx.closePath()
    ctx.lineWidth = ring === 0 ? 1.1 : 0.7
    ctx.strokeStyle = ring % 2 ? '#d4af6a64' : '#ddba777f'
    ctx.stroke()
  }
  ctx.beginPath()
  ctx.arc(0, 0, radius * 1.085, 0, TAU)
  ctx.strokeStyle = '#d2a8634c'
  ctx.stroke()
  ctx.restore()
}

export function epilogue(scale, ornament) {
  const frame = plate(scale, 540, 960, ctx => ctx.drawImage(ornament, 0, 0, 540, 960))
  return (ctx, time) => {
    const t = time - 31
    ctx.fillStyle = gradient(ctx, 30, 0, 530, 960, '#0d3734', '#123d34', '#061f22', '#0a282b')
    ctx.fillRect(0, 0, 540, 960)
    ctx.fillStyle = glow(ctx, 270 + Math.sin(t * 0.57) * 43, 241 + t * 12, 365, '#55916835', '#1a684a00')
    ctx.fillRect(0, 0, 540, 960)
    ctx.save()
    ctx.globalAlpha = 0.76 + Math.sin(t * 0.64) * 0.13
    drawPlate(ctx, frame, 540, 960)
    rosette(ctx, 270, 233, 68 + Math.sin(t * 0.55) * 2, t)
    rosette(ctx, 270, 796, 37, -t)
    ctx.restore()
    dust(ctx, time, 0.53 * smooth(31, 32, time))
    quotation(ctx, time)
  }
}
