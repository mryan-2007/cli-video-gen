import { HEIGHT, WIDTH, mix, smooth } from './math.js'

export function camera(ctx, { x = 0, y = 0, zoom = 1 } = {}) {
  ctx.translate(WIDTH / 2, HEIGHT / 2)
  ctx.scale(zoom, zoom)
  ctx.translate(-WIDTH / 2 - x, -HEIGHT / 2 - y)
}

export function moveCamera(from, to, start, end, time) {
  const amount = smooth(start, end, time)
  return {
    x: mix(from.x, to.x, amount),
    y: mix(from.y, to.y, amount),
    zoom: mix(from.zoom, to.zoom, amount)
  }
}

export function parallax(ctx, offset, depth, paint) {
  ctx.save()
  ctx.translate(-offset * depth, 0)
  paint(ctx)
  ctx.restore()
}
