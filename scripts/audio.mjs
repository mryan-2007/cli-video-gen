import { execFileSync } from 'node:child_process'
import { Buffer } from 'node:buffer'
import { SAMPLE_RATE } from '../src/engine/audio-cues.js'
import { clamp, smooth } from '../src/engine/math.js'
import { DURATION } from '../src/engine/timeline.js'

export const FILM_SAMPLES = SAMPLE_RATE * DURATION
export const sampleAt = time => Math.round(time * SAMPLE_RATE)
const block = sampleAt(0.02)
export const amp = db => 10 ** (db / 20)

export function decodePcm(file, { rate = SAMPLE_RATE, channels = 1, tempo = 1 } = {}) {
  const args = ['-v', 'error', '-xerror', '-i', file, '-map', '0:a:0', '-vn', '-sn']
  if (tempo !== 1) args.push('-af', `atempo=${tempo}`)
  args.push('-ac', String(channels), '-ar', String(rate), '-c:a', 'pcm_s16le', '-f', 's16le', 'pipe:1')
  const bytes = execFileSync('ffmpeg', args, { maxBuffer: 20 * 1024 * 1024 })
  return new Int16Array(bytes.buffer, bytes.byteOffset, bytes.length / 2)
}

export function activeSpeech(samples, from = 0, to = samples.length) {
  let peak = 0
  const rms = []
  for (let i = from; i < to; i += block) {
    let power = 0
    const stop = Math.min(i + block, to)
    for (let j = i; j < stop; j++) power += (samples[j] / 32768) ** 2
    const level = Math.sqrt(power / (stop - i))
    rms.push(level)
    peak = Math.max(peak, level)
  }
  const threshold = Math.max(amp(-46), peak * 0.06)
  const first = rms.findIndex(level => level > threshold)
  if (first < 0) return null
  const last = rms.findLastIndex(level => level > threshold)
  const active = rms.filter(level => level > peak * 0.14 && level > threshold)
  return {
    start: (from + first * block) / SAMPLE_RATE,
    end: Math.min(to, from + (last + 1) * block) / SAMPLE_RATE,
    rms: Math.sqrt(active.reduce((sum, level) => sum + level ** 2, 0) / active.length)
  }
}

export function processVoice(samples, voice, offset, normalizedRms, fadeSeconds = 0.025) {
  const peak = samples.reduce((max, sample) => Math.max(max, Math.abs(sample) / 32768), 0)
  if (!peak || !normalizedRms || offset + samples.length > voice.length) throw new Error('Narration does not fit in the film.')
  const gain = Math.min(amp(-19) / normalizedRms, 0.85 / peak, 8)
  const ramp = sampleAt(fadeSeconds)
  for (let i = 0; i < samples.length; i++) {
    const edge = Math.min(i, samples.length - 1 - i)
    voice[offset + i] = samples[i] / 32768 * gain * smooth(0, ramp, edge)
  }
  return 20 * Math.log10(gain * normalizedRms)
}

export function wavBuffer(samples, channels = 1) {
  const byteLength = samples.length * 2
  const wav = Buffer.allocUnsafe(44 + byteLength)
  wav.write('RIFF', 0)
  wav.writeUInt32LE(36 + byteLength, 4)
  wav.write('WAVEfmt ', 8)
  wav.writeUInt32LE(16, 16)
  wav.writeUInt16LE(1, 20)
  wav.writeUInt16LE(channels, 22)
  wav.writeUInt32LE(SAMPLE_RATE, 24)
  wav.writeUInt32LE(SAMPLE_RATE * channels * 2, 28)
  wav.writeUInt16LE(channels * 2, 32)
  wav.writeUInt16LE(16, 34)
  wav.write('data', 36)
  wav.writeUInt32LE(byteLength, 40)
  for (let i = 0; i < samples.length; i++) wav.writeInt16LE(Math.round(clamp(samples[i], -1, 1) * 32767), 44 + i * 2)
  return wav
}

export function mixSound(bed, voice) {
  if (!voice) return bed
  const out = new Float32Array(FILM_SAMPLES * 2)
  const lookahead = sampleAt(0.065)
  const fast = 1 - Math.exp(-1 / (0.015 * SAMPLE_RATE))
  const slow = 1 - Math.exp(-1 / (0.28 * SAMPLE_RATE))
  let duck = 0
  let peak = 0
  for (let i = 0; i < FILM_SAMPLES; i++) {
    const speech = Math.abs(voice[i + lookahead] ?? 0)
    const target = smooth(0.003, 0.063, speech)
    duck += (target - duck) * (target > duck ? fast : slow)
    const ambience = 0.84 * (1 - duck * 0.72)
    for (let channel = 0; channel < 2; channel++) {
      const j = 2 * i + channel
      out[j] = bed.readInt16LE(44 + j * 2) / 32768 * ambience + voice[i]
      peak = Math.max(peak, Math.abs(out[j]))
    }
  }
  // Preserve headroom for AAC overshoot with one gain for the entire mix.
  if (peak > amp(-2)) {
    const gain = amp(-2) / peak
    for (let i = 0; i < out.length; i++) out[i] *= gain
  }
  return wavBuffer(out, 2)
}
