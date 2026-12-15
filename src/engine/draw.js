const paths = new Map()

export function shape(ctx, d, fill, stroke, width = 1) {
  if (!paths.has(d)) paths.set(d, new Path2D(d))
  const path = paths.get(d)
  if (fill) {
    ctx.fillStyle = fill
    ctx.fill(path)
  }
  if (stroke) {
    ctx.strokeStyle = stroke
    ctx.lineWidth = width
    ctx.stroke(path)
  }
}

export function ellipse(ctx, x, y, rx, ry, fill, rotation = 0) {
  ctx.beginPath()
  ctx.ellipse(x, y, rx, ry, rotation, 0, Math.PI * 2)
  ctx.fillStyle = fill
  ctx.fill()
}

export function line(ctx, points, stroke, width = 1) {
  ctx.beginPath()
  ctx.moveTo(...points[0])
  for (const point of points.slice(1)) ctx.lineTo(...point)
  ctx.strokeStyle = stroke
  ctx.lineWidth = width
  ctx.stroke()
}

export function gradient(ctx, x0, y0, x1, y1, ...colors) {
  const paint = ctx.createLinearGradient(x0, y0, x1, y1)
  colors.forEach((color, i) => paint.addColorStop(i / (colors.length - 1), color))
  return paint
}

export function glow(ctx, x, y, radius, color, end = 'transparent') {
  const paint = ctx.createRadialGradient(x, y, 0, x, y, radius)
  paint.addColorStop(0, color)
  paint.addColorStop(1, end)
  return paint
}

export function plate(scale, width, height, paint) {
  const canvas = document.createElement('canvas')
  canvas.width = Math.ceil(width * scale)
  canvas.height = Math.ceil(height * scale)
  const ctx = canvas.getContext('2d')
  ctx.scale(scale, scale)
  paint(ctx)
  return canvas
}

export function drawPlate(ctx, canvas, width, height, x = 0, y = 0) {
  ctx.drawImage(canvas, x, y, width, height)
}
