import { buildFilmScenes } from '../scenes/film-scenes.js'
import { finish, grainPattern } from '../effects/lighting.js'
import { HEIGHT, WIDTH } from './math.js'
import { caption, captionLayout, openingTitle } from './text.js'
import { activeCue, plannedCues } from './subtitles.js'
import { sampleTimeline } from './timeline.js'

export async function createFilm(canvas, { grain = true, readback = false, buildScenes = buildFilmScenes, timeline = sampleTimeline } = {}) {
  const scale = canvas.width / WIDTH
  const ctx = canvas.getContext('2d', { alpha: false, willReadFrequently: readback })
  const texture = grain ? grainPattern(ctx) : null
  const [shots] = await Promise.all([buildScenes(scale), document.fonts.ready])
  const incoming = document.createElement('canvas')
  incoming.width = canvas.width
  incoming.height = canvas.height
  const composite = incoming.getContext('2d', { alpha: false })

  function paint(target, shot, time) {
    target.save()
    target.setTransform(scale, 0, 0, scale, 0, 0)
    target.globalAlpha = 1
    target.globalCompositeOperation = 'source-over'
    target.beginPath()
    target.fillStyle = '#162528'
    target.fillRect(0, 0, WIDTH, HEIGHT)
    shots[shot.id](target, time)
    target.restore()
  }

  function renderFrame(seconds, cues = plannedCues) {
    if (!Number.isFinite(seconds)) throw new TypeError('Pass a finite timestamp in seconds.')
    const { time, primary, secondary, blend } = timeline(seconds)
    paint(ctx, primary, time)
    if (secondary && blend > 0) paint(composite, secondary, time)
    ctx.save()
    ctx.setTransform(scale, 0, 0, scale, 0, 0)
    if (secondary && blend > 0) {
      ctx.globalAlpha = blend
      ctx.drawImage(incoming, 0, 0, WIDTH, HEIGHT)
      ctx.globalAlpha = 1
    }
    finish(ctx, time, texture)
    openingTitle(ctx, time)
    caption(ctx, activeCue(cues, time), time)
    ctx.restore()
  }

  return { renderFrame, inspectCaption: text => captionLayout(ctx, text) }
}
