import { DURATION, SHOTS } from '../src/engine/timeline.js'

export const INSPECTION_TIMES = [
  ...SHOTS.map(shot => [shot.still, shot.id]),
  ...SHOTS.slice(1).flatMap(({ start }) => [-0.26, 0.32, 1.15].map(delta => [start + delta, 'transition'])),
  ...[11, 12, 13, 14, 15, 16, 17].map(time => [time, 'street-to-rain'])
].sort((a, b) => a[0] - b[0])

export async function openCapture(browser, url, scale, grain = true) {
  const page = await browser.newPage({ viewport: { width: 540 * scale, height: 960 * scale }, deviceScaleFactor: 1 })
  page.on('pageerror', error => console.error(error))
  await page.goto(`${url}/?capture=1&scale=${scale}&grain=${Number(grain)}`)
  await page.waitForFunction(() => window.filmError || typeof window.renderFrame === 'function', undefined, { timeout: 45_000 })
  const issue = await page.evaluate(scale => {
    const canvas = document.querySelector('#film')
    return window.filmError ?? (canvas.width === 540 * scale && canvas.height === 960 * scale ? null : 'Canvas size does not match the render mode.')
  }, scale)
  if (issue) throw new Error(issue)
  return page
}

export async function inspectBrowser(browser, url, cues) {
  const page = await openCapture(browser, url, 1, false)
  try {
    const result = await page.evaluate(({ cues, times, duration }) => {
      const film = document.querySelector('#film')
      const thumb = document.createElement('canvas')
      thumb.width = 90
      thumb.height = 160
      const ctx = thumb.getContext('2d', { willReadFrequently: true })
      function capture(time) {
        window.renderFrame(time, cues)
        ctx.drawImage(film, 0, 0, thumb.width, thumb.height)
        return ctx.getImageData(0, 0, thumb.width, thumb.height).data
      }
      function difference(left, right) {
        let sum = 0
        for (let i = 0; i < left.length; i += 4) {
          sum += Math.abs(left[i] - right[i]) + Math.abs(left[i + 1] - right[i + 1]) + Math.abs(left[i + 2] - right[i + 2])
        }
        return sum / (thumb.width * thumb.height * 3)
      }
      const checks = times.map(([time, tag]) => {
        const before = capture(time)
        capture((time + 8.317) % duration)
        const replay = capture(time)
        let min = 255
        let max = 0
        for (let i = 0; i < before.length; i += 4) {
          const luma = before[i] * 0.21 + before[i + 1] * 0.72 + before[i + 2] * 0.07
          min = Math.min(min, luma)
          max = Math.max(max, luma)
        }
        return { time, tag, repeatDifference: difference(before, replay), contrast: max - min }
      })
      const critical = []
      let previous = capture(11)
      for (let i = 1; i <= 180; i++) {
        const time = 11 + i / 30
        const pixels = capture(time)
        critical.push({ time, difference: difference(previous, pixels) })
        previous = pixels
      }
      const layouts = cues.filter(cue => !cue.card).map(cue => ({ id: cue.id, ...window.inspectCaption(cue.text) }))
      return { checks, critical, layouts }
    }, { cues, times: INSPECTION_TIMES, duration: DURATION })
    const failures = []
    if (result.checks.some(frame => frame.repeatDifference !== 0 || frame.contrast <= 27)) {
      failures.push('A browser still was blank or changed when rendered out of order.')
    }
    if (result.critical.some(frame => frame.difference <= 0.025)) {
      failures.push('Browser output froze between 11 and 17 seconds.')
    }
    if (result.critical.some(frame => frame.difference >= 18)) {
      failures.push('Unexpected jump in browser output between 11 and 17 seconds.')
    }
    if (result.layouts.some(cue => cue.lines.length > 2 || Math.max(...cue.widths) > 428)) {
      failures.push('A subtitle exceeds the portrait safe area.')
    }
    return { ...result, failures }
  } finally {
    await page.close()
  }
}
