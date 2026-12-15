import { join } from 'node:path'
import { ROOT } from './server.mjs'

const modes = {
  preview: { width: 540, height: 960, fps: 15, crf: 18, scale: 1, level: '3.1' },
  final: { width: 1080, height: 1920, fps: 30, crf: 17, scale: 2, level: '4.1' }
}

export function formatFor(mode) {
  if (!Object.hasOwn(modes, mode)) throw new Error('Choose a render mode of preview or final.')
  return modes[mode]
}

export const OUTPUT = join(ROOT, 'output')
export const MOVIE = join(OUTPUT, 'the-weight-of-words.mp4')
