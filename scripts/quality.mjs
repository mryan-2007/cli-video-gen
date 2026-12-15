import assert from 'node:assert/strict'
import { DURATION, SHOTS } from '../src/engine/timeline.js'

const WIDTH = 72
const HEIGHT = 128
export const THUMBNAIL_PIXELS = WIDTH * HEIGHT

function change(a, b) {
  let total = 0
  for (let i = 0; i < a.length; i++) total += Math.abs(a[i] - b[i])
  return total / a.length
}

export function checkMotion(bytes, fps, shots = SHOTS) {
  const frames = bytes.length / THUMBNAIL_PIXELS
  assert.equal(frames, DURATION * fps, 'Decoded thumbnail count')
  const view = frame => bytes.subarray(frame * THUMBNAIL_PIXELS, (frame + 1) * THUMBNAIL_PIXELS)
  const span = Math.round(fps / 4)
  let repeatRun = 0
  let longestRepeat = 0
  const summary = shots.map(shot => ({ id: shot.id, sampled: 0, minimumQuarterSecondChange: null, quiet: 0, allowsStillness: shot.minimumMotion === 'quiet' }))
  const critical = []
  for (let i = 1; i < frames; i++) {
    const time = i / fps
    const a = view(i - 1)
    const b = view(i)
    let low = 255
    let high = 0
    for (const value of b) {
      low = Math.min(low, value)
      high = Math.max(high, value)
    }
    assert(high - low >= 23, `Blank or low-contrast frame at ${time.toFixed(3)}s`)
    const index = shots.findLastIndex(shot => time >= shot.start)
    const shot = summary[index]
    const adjacent = change(a, b)
    if (adjacent < 0.015 && !shot.allowsStillness) repeatRun++
    else repeatRun = 0
    longestRepeat = Math.max(longestRepeat, repeatRun)
    assert(adjacent < 20, `Abrupt decoded frame change at ${time.toFixed(3)}s`)
    if (i < span || i % span || time - span / fps < shots[index].start) continue
    const relativeChange = change(view(i - span), b)
    shot.sampled++
    shot.minimumQuarterSecondChange = Math.min(shot.minimumQuarterSecondChange ?? Infinity, relativeChange)
    if (relativeChange < 0.10) shot.quiet++
    if (time > 11 && time <= 17.25) {
      critical.push({ time, change: relativeChange })
      assert(relativeChange > 0.17, `Possible visual hold at ${time.toFixed(3)}s in the street-to-rain passage.`)
    }
  }
  assert(longestRepeat < Math.ceil(fps * 0.18), 'Repeated frame sequence in a live-action shot.')
  for (const shot of summary) {
    assert(shot.sampled > 0 && (shot.allowsStillness || shot.quiet * 3 < shot.sampled), `Too many motionless frames in ${shot.id}.`)
  }
  return { frames, longestRepeat, shots: summary, critical }
}

export function correlation(signal, reference, from, to, lag = 0, step = 1) {
  let a2 = 0
  let b2 = 0
  let ab = 0
  for (let i = Math.max(from, -lag); i < Math.min(to, signal.length - lag, reference.length); i += step) {
    const a = signal[i + lag]
    const b = reference[i]
    a2 += a * a
    b2 += b * b
    ab += a * b
  }
  return a2 && b2 ? ab / Math.sqrt(a2 * b2) : 0
}
