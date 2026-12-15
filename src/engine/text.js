import { WIDTH, gate, smooth } from './math.js'
import { gradient, line } from './draw.js'
import { ATTRIBUTION, QUOTE, SOURCE, TITLE } from './timeline.js'

const serif = 'Georgia, "Liberation Serif", serif'
const sans = 'Arial, "Liberation Sans", sans-serif'

function paragraph(ctx, words, x, y, width, leading) {
  const lines = []
  let current = ''
  for (const word of words.split(' ')) {
    const next = current ? current + ' ' + word : word
    if (current && ctx.measureText(next).width > width) {
      lines.push(current)
      current = word
    } else current = next
  }
  lines.push(current)
  lines.forEach((text, i) => ctx.fillText(text, x, y + i * leading))
}

export function caption(ctx, shot, time) {
  if (!shot.caption) return
  const delays = { courtyard: 2.5, streets: 0.85, rain: 1.1, apology: 0.25 }
  ctx.save()
  ctx.globalAlpha = gate(shot.start + delays[shot.id], shot.end, time, 0.55)
  ctx.fillStyle = gradient(ctx, 0, 782, 0, 960, 'transparent', '#0b1517e8')
  ctx.fillRect(0, 782, WIDTH, 178)
  ctx.textAlign = 'center'
  ctx.font = `italic 26px ${serif}`
  ctx.fillStyle = '#fff4db'
  ctx.shadowColor = '#110d10'
  ctx.shadowBlur = 5
  paragraph(ctx, shot.caption, WIDTH / 2, 855, 445, 32)
  ctx.restore()
}

export function openingTitle(ctx, time) {
  const opacity = gate(0.1, 2.48, time, 0.56)
  if (!opacity) return
  ctx.save()
  ctx.globalAlpha *= opacity
  ctx.fillStyle = gradient(ctx, 0, 0, 0, 245, '#281a1abf', '#32221961', 'transparent')
  ctx.fillRect(0, 0, WIDTH, 245)
  ctx.textAlign = 'center'
  ctx.fillStyle = '#fff0c9'
  ctx.font = `italic 43px ${serif}`
  ctx.fillText(TITLE, 270, 160)
  line(ctx, [[216, 182], [324, 182]], '#f8cf8a', 0.8)
  ctx.restore()
}

export function quotation(ctx, time) {
  ctx.save()
  ctx.globalAlpha *= smooth(31.35, 32.3, time)
  ctx.textAlign = 'center'
  ctx.fillStyle = '#b89155'
  ctx.font = `italic 73px ${serif}`
  ctx.fillText('“', 264, 394)
  ctx.fillStyle = '#f8e9c9'
  ctx.font = `37px ${serif}`
  // Keep the English excerpt intact while composing line breaks for a portrait screen.
  const lastLine = 'should speak good'
  const lines = ['Whoever believes in Allah', 'and the Last Day', lastLine, 'or remain silent.']
  if (lines.join(' ') === QUOTE) {
    lines.forEach((text, i) => ctx.fillText(text, 270, 428 + i * 48))
  } else paragraph(ctx, QUOTE, 270, 428, 440, 48)
  line(ctx, [[227, 619], [313, 619]], '#a5824d', 0.8)
  ctx.fillStyle = '#e1bf7c'
  ctx.font = `19px ${sans}`
  ctx.fillText(ATTRIBUTION, 270, 660)
  ctx.fillStyle = '#c9b894'
  ctx.font = `15px ${sans}`
  ctx.fillText(SOURCE.replace('https://', ''), 270, 689)
  ctx.restore()
}
