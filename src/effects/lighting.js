import { glow } from '../engine/draw.js'
import { HEIGHT, WIDTH, rng } from '../engine/math.js'

export function sunlight(ctx, t, x, y, intensity = 1) {
  ctx.save()
  ctx.globalCompositeOperation = 'screen'
  ctx.globalAlpha *= intensity
  ctx.fillStyle = glow(ctx, x, y, 375, '#ffbc555e', '#ff9e3600')
  ctx.fillRect(0, 0, WIDTH, HEIGHT)
  for (let i = 0; i < 5; i++) {
    const offset = i * 18 + Math.sin(t * 0.65 + i) * 8
    ctx.beginPath()
    ctx.moveTo(x + offset, y - 55)
    ctx.lineTo(x + offset + 13, y - 54)
    ctx.lineTo(x - 400 + offset * 2.9, 835)
    ctx.lineTo(x - 452 + offset * 2.9, 835)
    ctx.closePath()
    ctx.fillStyle = glow(ctx, x, y + 95, 650, '#ffd69421', '#ffdc9900')
    ctx.fill()
  }
  ctx.restore()
}

export function finish(ctx, t, grain) {
  ctx.save()
  ctx.fillStyle = glow(ctx, 270, 453, 580, '#16141a00', '#110e1b6b')
  ctx.fillRect(0, 0, WIDTH, HEIGHT)
  const step = Math.floor(t * 12)
  const x = (step * 37) % 137
  const y = (step * 53) % 137
  ctx.globalAlpha = 0.22
  ctx.translate(-x, -y)
  ctx.fillStyle = grain
  ctx.fillRect(0, 0, WIDTH + 137, HEIGHT + 137)
  ctx.restore()
}

export function grainPattern(ctx) {
  const tile = document.createElement('canvas')
  tile.width = tile.height = 137
  const paint = tile.getContext('2d')
  const image = paint.createImageData(137, 137)
  const random = rng(194)
  for (let i = 0; i < image.data.length; i += 4) {
    const noise = random()
    image.data[i] = image.data[i + 1] = image.data[i + 2] = noise > 0.5 ? 255 : 0
    image.data[i + 3] = Math.round(Math.abs(noise - 0.5) * 107)
  }
  paint.putImageData(image, 0, 0)
  return ctx.createPattern(tile, 'repeat')
}
