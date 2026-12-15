import narration from '../../narration-timed.json' with { type: 'json' }
import { clamp, smooth } from './math.js'

export const TITLE = narration.title
export const DURATION = narration.duration
export const QUOTE = narration.segments.find(segment => segment.card).text
export const ATTRIBUTION = narration.reference.citation
export const SOURCE = narration.reference.url
export const NARRATION = narration.segments

export const SHOTS = [
  { id: 'courtyard', start: 0, end: 7, still: 4.3 },
  { id: 'streets', start: 7, end: 15, still: 10.8, dissolve: [0, 0.92] },
  { id: 'rain', start: 15, end: 23, still: 19, dissolve: [0.53, 1.08] },
  { id: 'apology', start: 23, end: 31, still: 28.4 },
  { id: 'epilogue', start: 31, end: 40, still: 36, dissolve: [0, 1.21], minimumMotion: 'quiet' }
]

export function sampleTimeline(seconds) {
  const time = clamp(seconds, 0, DURATION)
  const index = SHOTS.findLastIndex(shot => time >= shot.start)
  const shot = SHOTS[index]
  const incoming = [shot, SHOTS[index + 1]].find(candidate => {
    if (!candidate?.dissolve) return false
    const [before, after] = candidate.dissolve
    return time >= candidate.start - before && time < candidate.start + after
  })
  if (!incoming) return { time, shot, primary: shot, secondary: null, blend: 0 }
  const [before, after] = incoming.dissolve
  return {
    time, shot, primary: SHOTS[SHOTS.indexOf(incoming) - 1], secondary: incoming,
    blend: smooth(incoming.start - before, incoming.start + after, time)
  }
}
