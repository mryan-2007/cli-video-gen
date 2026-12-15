import { courtyard } from '../scenes/courtyard.js'
import { epilogue } from '../scenes/epilogue.js'
import { wetCourtyard } from '../scenes/rain.js'
import { streets } from '../scenes/streets.js'
import { finish, grainPattern } from '../effects/lighting.js'
import { HEIGHT, WIDTH } from './math.js'
import { caption, openingTitle } from './text.js'
import { sampleTimeline } from './timeline.js'

export async function createFilm(canvas) {
  const scale = canvas.width / WIDTH
  const ctx = canvas.getContext('2d', { alpha: false })
  const grain = grainPattern(ctx)
  const ornament = new Image()
  ornament.src = new URL('../../assets/ornament.svg', import.meta.url)
  await ornament.decode()

  const wet = wetCourtyard(scale)
  const shots = {
    courtyard: courtyard(scale),
    streets: streets(scale),
    rain: wet,
    apology: wet,
    epilogue: epilogue(scale, ornament)
  }
  const incoming = document.createElement('canvas')
  incoming.width = canvas.width
  incoming.height = canvas.height
  const composite = incoming.getContext('2d', { alpha: false })

  function paint(target, shot, time) {
    target.setTransform(scale, 0, 0, scale, 0, 0)
    target.fillStyle = '#162528'
    target.fillRect(0, 0, WIDTH, HEIGHT)
    shots[shot.id](target, time)
  }

  return function renderFrame(seconds) {
    if (!Number.isFinite(seconds)) throw new TypeError('Pass a finite timestamp in seconds.')
    const { time, shot, outgoing, blend } = sampleTimeline(seconds)
    paint(ctx, outgoing ?? shot, time)
    if (outgoing && blend > 0) {
      paint(composite, shot, time)
      ctx.save()
      ctx.globalAlpha = blend
      ctx.drawImage(incoming, 0, 0, WIDTH, HEIGHT)
      ctx.restore()
    }
    finish(ctx, time, grain)
    openingTitle(ctx, time)
    caption(ctx, shot, time)
  }
}
