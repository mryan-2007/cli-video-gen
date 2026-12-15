import { NARRATION } from './timeline.js'

export function activeCue(cues, time) {
  return cues.find(cue => !cue.card && time >= cue.start && time < cue.end)
}

export const plannedCues = NARRATION.map(({ id, text, start, end, card }) => ({ id, text, start, end, card }))

function clock(seconds) {
  const millis = Math.round(seconds * 1000)
  const hours = Math.floor(millis / 3_600_000)
  const minutes = Math.floor(millis / 60_000) % 60
  const secs = Math.floor(millis / 1000) % 60
  const fixed = [hours, minutes, secs].map(value => String(value).padStart(2, '0')).join(':')
  return fixed + '.' + String(millis % 1000).padStart(3, '0')
}

export function webVtt(cues) {
  return 'WEBVTT\n\n' + cues.map(cue => `${cue.id}\n${clock(cue.start)} --> ${clock(cue.end)}\n${cue.text}\n`).join('\n')
}
