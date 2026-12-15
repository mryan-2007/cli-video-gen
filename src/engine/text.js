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

export function captionLayout(ctx, text) {
  ctx.save()
  ctx.font = `600 25px ${sans}`
  const words = text.split(' ')
  const lines = []
  let line = ''
  for (const word of words) {
    const next = line ? line + ' ' + word : word
    if (line && ctx.measureText(next).width > 428) {
      lines.push(line)
      line = word
    } else line = next
  }
  lines.push(line)
  const widths = lines.map(line => ctx.measureText(line).width)
  ctx.restore()
  return { lines, widths }
}

export function caption(ctx, cue, time) {
  if (!cue) return
  const { lines, widths } = captionLayout(ctx, cue.text)
  ctx.save()
  ctx.globalAlpha *= gate(cue.start, cue.end, time, 0.09)
  ctx.font = `600 25px ${sans}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  const width = Math.ceil(Math.max(...widths)) + 32
  const y = 848 - (lines.length - 1) * 16
  ctx.fillStyle = '#081416df'
  ctx.beginPath()
  ctx.roundRect((WIDTH - width) / 2, y - 21, width, lines.length * 32 + 10, 7)
  ctx.fill()
  ctx.fillStyle = '#fff4df'
  lines.forEach((text, i) => ctx.fillText(text, WIDTH / 2, y + i * 32))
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
