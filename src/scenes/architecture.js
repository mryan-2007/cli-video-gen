import { ellipse, gradient, line, shape } from '../engine/draw.js'
import { rng } from '../engine/math.js'

export const warm = {
  base: '#b88469', light: '#e8b88a', deep: '#77535a', joint: '#704d563a',
  stones: ['#a46a5b', '#d69e77', '#e2ae81', '#a97969', '#c48a70'],
  shade: '#4d3e46', trim: '#edc293', accent: '#765860',
  floor: ['#936866', '#a57369', '#bd8d76', '#c49982', '#98675e']
}
export const cool = {
  base: '#596d75', light: '#92a3a1', deep: '#394653', joint: '#28364579',
  stones: ['#51616b', '#788b8a', '#61747a', '#627c7f', '#809396'],
  shade: '#293c4a', trim: '#9eb1ac', accent: '#4c606f',
  floor: ['#4c626a', '#536d74', '#546970', '#668185', '#435e67']
}

export function wall(ctx, x, y, w, h, palette, seed) {
  const random = rng(seed)
  ctx.fillStyle = gradient(ctx, x, y, x + w, y + h * 0.4, palette.deep, palette.base, palette.light)
  ctx.fillRect(x, y, w, h)
  ctx.save()
  ctx.beginPath()
  ctx.rect(x, y, w, h)
  ctx.clip()
  for (let row = 0, top = y; top < y + h; row++) {
    const height = 18 + random() * 19
    for (let left = x - (row % 2) * 28; left < x + w;) {
      const width = 33 + random() * 60
      ctx.globalAlpha = 0.2 + random() * 0.32
      ctx.fillStyle = palette.stones[Math.floor(random() * 5)]
      ctx.fillRect(left + 1, top + 1, width - 2, height - 2)
      line(ctx, [[left, top + height], [left + width, top + height - random() * 2], [left + width, top + 2]], palette.joint, 1)
      if (random() > 0.78) line(ctx, [[left + 4, top + 5], [left + 14, top + 7], [left + 28, top + 5]], palette.trim, 0.8)
      left += width
    }
    top += height
  }
  ctx.restore()
  ctx.fillStyle = palette.deep
  ctx.fillRect(x, y + h - 10, w, 10)
  ctx.fillStyle = palette.trim
  ctx.fillRect(x, y, w, 3)
}

export function arch(ctx, x, y, w, h, palette, { door = false, opening = false } = {}) {
  ctx.save()
  ctx.translate(x, y)
  ctx.scale(w / 100, h / 160)
  const archway = 'M-50 160V55Q-47 21 0 0Q47 21 50 55V160Z'
  shape(ctx, archway, palette.deep, palette.trim, 5)
  shape(ctx, 'M-43 158V56Q-36 24 0 7Q36 24 43 56V158Z', opening
    ? gradient(ctx, 0, 8, 0, 157, '#f5ca8f', '#d7a480', '#907480')
    : gradient(ctx, 0, 6, 0, 159, palette.shade, palette.deep), palette.accent, 2)
  if (opening) {
    shape(ctx, 'M-42 80L-33 66-28 72-16 58-6 65 2 54 14 68 20 57 38 70 42 99V159H-42Z', '#b58679')
    shape(ctx, 'M-42 111L-25 88-16 98-1 84 17 105 25 91 42 99V159H-42Z', '#927578')
    shape(ctx, 'M-42 125L-25 107-13 111 2 101 17 116 32 109 42 119V159H-42Z', '#806973')
    shape(ctx, 'M-12 159L-6 121 0 116 5 125 19 159Z', '#bf9785')
  }
  for (let row = 60; row < 158; row += 18) {
    line(ctx, [[-55, row], [-44, row + 1]], palette.shade, 1.1)
    line(ctx, [[44, row + 1], [55, row]], palette.shade, 1.1)
  }
  for (const side of [-1, 1]) {
    line(ctx, [[side * 8, 3], [side * 10, 12]], palette.shade)
    line(ctx, [[side * 22, 12], [side * 22, 20]], palette.shade)
    line(ctx, [[side * 37, 24], [side * 34, 31]], palette.shade)
    line(ctx, [[side * 49, 44], [side * 43, 46]], palette.shade)
  }
  if (door) {
    shape(ctx, 'M-38 160V64Q0 55 38 64V160Z', palette.deep, palette.accent, 2)
    for (let slat = -33; slat <= 34; slat += 8) line(ctx, [[slat, 65], [slat + 0.6, 159]], palette.shade, 1.35)
    shape(ctx, 'M-36 88H36V93H-36Z M-36 133H36V138H-36Z', palette.shade)
    ellipse(ctx, 7, 111, 2.5, 4, palette.trim)
  } else if (!opening) {
    for (let col = -28; col <= 28; col += 14) line(ctx, [[col, 51], [col, 157]], palette.accent, 2)
    line(ctx, [[-38, 108], [38, 108]], palette.accent, 2)
    for (let col = -27; col <= 27; col += 18) {
      ctx.save()
      ctx.translate(col, 95)
      shape(ctx, 'M0 -12L7 0 0 12-7 0Z', null, palette.accent, 1)
      ctx.restore()
    }
  }
  ctx.restore()
}

export function paving(ctx, from, width, palette, seed, vanishing = width * 0.46) {
  const random = rng(seed)
  ctx.fillStyle = gradient(ctx, 0, from, 0, 1030, palette.base, palette.deep)
  ctx.fillRect(-30, from, width + 60, 1030 - from)
  for (let row = 0, y = from; y < 1030; row++) {
    const step = 10 + (y - from) * 0.085
    const spacing = 38 + (y - from) * 0.14
    const stagger = row % 2 * spacing / 2
    for (let x = -spacing + stagger; x < width + spacing; x += spacing) {
      const shift = (x - vanishing) * 0.028
      ctx.beginPath()
      ctx.moveTo(x, y + 1)
      ctx.lineTo(x + spacing - 2, y + random() * 2)
      ctx.lineTo(x + spacing + shift - 1, y + step - 1)
      ctx.lineTo(x + shift, y + step)
      ctx.closePath()
      ctx.fillStyle = palette.floor[Math.floor(random() * 5)]
      ctx.fill()
      if (random() > 0.65) line(ctx, [[x + 4, y + 2], [x + spacing * 0.7, y + 2.5]], palette.joint, 1)
    }
    y += step
  }
}

export function lantern(ctx, x, y, scale, lit = true) {
  ctx.save()
  ctx.translate(x, y)
  ctx.scale(scale, scale)
  shape(ctx, 'M-29 -27Q-21 -36-7 -35Q9 -34 6 -17M-29 -14Q-13 -13-16 -33M6 -19V-7', null, '#443743', 3.5)
  shape(ctx, 'M6 -10L-6 1-3 25 6 34 16 25 19 1Z', lit
    ? gradient(ctx, -6, 0, 19, 33, '#c47152', '#ffcf87', '#9c604b') : '#566067', '#40363e', 2)
  shape(ctx, 'M-6 1H19M-3 25H16M6 1V30M6 -10L0 1M-1 -3L16 -3', null, '#604046', 1.5)
  ctx.restore()
}

export function vessels(ctx, x, y, scale, palette) {
  ctx.save()
  ctx.translate(x, y)
  ctx.scale(scale, scale)
  shape(ctx, 'M-21 -36Q-30 -29-26 -16Q-22 0-10 0Q2 -2 9 -18Q13 -29 1 -35L3 -42H-23Z', gradient(ctx, -24, -35, 6, -9, palette.deep, palette.base, palette.trim), palette.deep, 1.1)
  ellipse(ctx, -10, -42, 13, 2.6, palette.deep)
  shape(ctx, 'M5 -27Q18 -31 21 -21 23 -12 8 -10M-24 -24Q-10 -19 7 -25M-23 -20Q-9 -15 6 -21', null, palette.deep, 2)
  shape(ctx, 'M20 -22Q9 -15 15 -5Q20 4 31 2Q41 -3 39 -15L34 -23Z', palette.base, palette.deep)
  ellipse(ctx, 27, -22, 7, 1.8, palette.deep)
  ctx.restore()
}

export function tree(ctx, x, y, scale, t, seed, rainy = false) {
  const random = rng(seed)
  ctx.save()
  ctx.translate(x, y)
  ctx.scale(scale, scale)
  shape(ctx, 'M-23 3Q-8 -35-17 -98Q-22 -140-47 -164L-37 -168Q-12 -153 0 -117Q2 -151 36 -188L45 -186Q19 -149 19 -117Q48 -153 71 -153L72 -145Q43 -134 21 -91Q17 -48 33 2Z',
    gradient(ctx, -24, -130, 34, -104, '#483842', rainy ? '#4b5358' : '#826054', '#55454b'), '#493d47', 1)
  shape(ctx, 'M-12 0Q3 -52-7 -104Q-14 -134-36 -159M17 -11Q5 -67 15 -102Q28 -127 53 -141M0 -102Q6 -147 32 -174', null, '#ad806258', 2)
  ctx.save()
  ctx.translate(Math.sin(t * 0.91 + seed) * 3, Math.cos(t * 1.3) * 1.6)
  const colors = rainy ? ['#3b5357', '#4d6465', '#597578', '#79918b', '#627e77'] : ['#55554d', '#6b694d', '#848053', '#b3955d', '#d4aa6e']
  for (let i = 0; i < 136; i++) {
    const a = random() * Math.PI * 2
    const r = Math.sqrt(random())
    const px = Math.cos(a) * r * 98 + Math.sin(t * 1.9 + a * 3) * r * 3
    const py = -162 + Math.sin(a) * r * 59 + Math.cos(px * 0.046) * 10
    const size = 2 + random() * 8
    ellipse(ctx, px, py, size * 1.3, size * 0.58, colors[Math.floor(random() * colors.length)], a * 0.51)
    if (i % 3 === 0) ellipse(ctx, px - 4, py + 3, size * 0.63, size * 0.23, colors[3], a + 0.38)
  }
  ctx.restore()
  ctx.restore()
}
