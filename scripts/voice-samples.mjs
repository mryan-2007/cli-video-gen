import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { OUTPUT } from './formats.mjs'
import { decodePcm, activeSpeech, processVoice, sampleAt, wavBuffer } from './audio.mjs'
import { synthesize } from './narration.mjs'
import { DEFAULT_VOICE, SAMPLE_VOICES, voiceOptions } from './voice-config.mjs'

const destination = join(OUTPUT, 'voice-samples')
const text = 'What can a few words take from someone? His friend never heard the first whisper.'
const settings = voiceOptions({ NARRATION_RATE: process.env.NARRATION_RATE, NARRATION_PITCH: process.env.NARRATION_PITCH })
await mkdir(destination, { recursive: true })
const temp = await mkdtemp(join(OUTPUT, '.speech-samples-'))
try {
  await synthesize(SAMPLE_VOICES.map(voice => ({ ...settings, id: voice, voice, text })), temp)
  const candidates = []
  for (const voice of SAMPLE_VOICES) {
    const raw = decodePcm(join(temp, voice + '.mp3'))
    const activity = activeSpeech(raw)
    if (!activity) throw new Error(`Silent comparison sample for ${voice}`)
    const clip = raw.subarray(Math.max(0, sampleAt(activity.start - 0.10)), sampleAt(activity.end + 0.13))
    const audio = new Float32Array(clip.length)
    const rms = processVoice(clip, audio, 0, activity.rms)
    await writeFile(join(destination, voice + '.wav'), wavBuffer(audio))
    candidates.push({ voice, seconds: activity.end - activity.start, rms })
  }
  await writeFile(join(destination, 'comparison.json'), JSON.stringify({ text, default: DEFAULT_VOICE, rate: settings.rate, pitch: settings.pitch, candidates }, null, 2) + '\n')
} finally {
  await rm(temp, { recursive: true, force: true })
}
