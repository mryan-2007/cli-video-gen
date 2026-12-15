import { join } from 'node:path'
import { ROOT } from './server.mjs'

const modes = {
  preview: { width: 540, height: 960, fps: 30, crf: 20, maxrate: '12M', bufsize: '20M', preset: 'veryfast', scale: 1, level: '3.2' },
  final: { width: 1080, height: 1920, fps: 60, crf: 17, maxrate: '32M', bufsize: '40M', preset: 'fast', scale: 2, level: '4.2' }
}

export function formatFor(mode) {
  if (!Object.hasOwn(modes, mode)) throw new Error('Choose a render mode of preview or final.')
  return modes[mode]
}

export const OUTPUT = join(ROOT, 'output')
export const MOVIE = join(OUTPUT, 'the-weight-of-words.mp4')
