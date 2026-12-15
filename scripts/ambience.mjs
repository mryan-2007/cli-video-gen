import { Buffer } from 'node:buffer'
import { ambienceLevels, FOOTSTEPS, SAMPLE_RATE } from '../src/engine/audio-cues.js'
import { clamp, rng, TAU } from '../src/engine/math.js'
import { DURATION } from '../src/engine/timeline.js'

export function ambienceWav() {
  const frames = SAMPLE_RATE * DURATION
  const dataSize = frames * 4
  const wav = Buffer.allocUnsafe(44 + dataSize)
  wav.write('RIFF', 0)
  wav.writeUInt32LE(36 + dataSize, 4)
  wav.write('WAVEfmt ', 8)
  wav.writeUInt32LE(16, 16)
  wav.writeUInt16LE(1, 20)
  wav.writeUInt16LE(2, 22)
  wav.writeUInt32LE(SAMPLE_RATE, 24)
  wav.writeUInt32LE(SAMPLE_RATE * 4, 28)
  wav.writeUInt16LE(4, 32)
  wav.writeUInt16LE(16, 34)
  wav.write('data', 36)
  wav.writeUInt32LE(dataSize, 40)

  const random = rng(29481)
  let rumble = 0
  let air = 0
  let side = 0
  let patter = 0
  let impact = 0
  let stepIndex = 0
  let levels
  for (let i = 0; i < frames; i++) {
    const time = i / SAMPLE_RATE
    const noise = random() * 2 - 1
    const other = random() * 2 - 1
    if (i % 64 === 0) levels = ambienceLevels(time)
    rumble += (noise - rumble) * 0.003
    air += (noise - air) * 0.053
    side += (other - side) * 0.038
    patter += (noise - patter) * 0.25
    impact = Math.max(0, impact * 0.973, noise > 0.9984 ? 1 : 0)

    const gust = 0.71 + 0.21 * Math.sin(time * 2.3) + 0.08 * Math.sin(time * 4.7)
    const wind = levels.wind * (rumble * 0.6 + air * 0.115) * gust
    const room = (levels.courtyard * 0.85 + levels.street * 0.38)
      * (rumble * 0.22 * (0.48 + 0.27 * Math.sin(time * 7.2) + 0.19 * Math.sin(time * 10.48)) + air * 0.04)
    const flutter = levels.flutter * (noise - air) * 0.078 * Math.pow(Math.max(0, Math.sin(time * 31 + Math.sin(time * 12))), 5)
    const shower = levels.rain * (air * 0.46 + (noise - patter) * 0.035 + patter * impact * 0.125)
    const stereo = (side * 0.075 * levels.wind + (other * 0.019 + side * 0.15) * levels.rain)
    const center = wind + room + flutter + shower
    let left = center + stereo
    let right = center - stereo

    while (stepIndex < FOOTSTEPS.length && time - FOOTSTEPS[stepIndex][0] >= 0.25) stepIndex++
    if (stepIndex < FOOTSTEPS.length) {
      const [start, pan, volume] = FOOTSTEPS[stepIndex]
      const age = time - start
      if (age > 0) {
        const envelope = Math.min(age * 145, 1) * Math.exp(-age * 24)
        const sound = envelope * volume * (Math.sin(TAU * (75 * age - 69 * age * age)) * 0.17 + patter * 0.23 + impact * noise * 0.04)
        left += sound * (1 - pan)
        right += sound * (1 + pan)
      }
    }
    wav.writeInt16LE(Math.round(clamp(left, -1, 1) * 32767), 44 + i * 4)
    wav.writeInt16LE(Math.round(clamp(right, -1, 1) * 32767), 46 + i * 4)
  }
  return wav
}
