import { clamp, smooth } from './math.js'

export const TITLE = 'The Weight of Words'
export const DURATION = 40
export const QUOTE = 'Whoever believes in Allah and the Last Day should speak good or remain silent.'
export const ATTRIBUTION = 'Sahih al-Bukhari 6018'
export const SOURCE = 'https://sunnah.com/bukhari/6018'

export const SHOTS = [
  { id: 'courtyard', start: 0, end: 7, still: 4.3, caption: 'It began with a few careless words.' },
  { id: 'streets', start: 7, end: 15, still: 10.8, blend: 0.8, caption: 'But words rarely stay where they are spoken.' },
  { id: 'rain', start: 15, end: 23, still: 19, blend: 1.1, caption: 'Someone lost a friend. Someone lost their peace.' },
  { id: 'apology', start: 23, end: 31, still: 28.4, caption: 'An apology could begin the healing. But it could not erase the past.' },
  { id: 'epilogue', start: 31, end: 40, still: 36, blend: 1.15 }
]

export function sampleTimeline(seconds) {
  const time = clamp(seconds, 0, DURATION)
  const index = SHOTS.findLastIndex(shot => time >= shot.start)
  const shot = SHOTS[index]
  const blend = shot.blend ? smooth(shot.start, shot.start + shot.blend, time) : 1
  return { time, shot, outgoing: blend < 1 ? SHOTS[index - 1] : null, blend }
}
