import { execFileSync } from 'node:child_process'
import { mkdir, readFile, stat, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { SAMPLE_RATE } from '../src/engine/audio-cues.js'
import { DURATION, NARRATION } from '../src/engine/timeline.js'
import { plannedCues, webVtt } from '../src/engine/subtitles.js'
import { ambienceWav } from './ambience.mjs'
import { activeSpeech, decodePcm, FILM_SAMPLES, mixSound, processVoice, sampleAt, wavBuffer } from './audio.mjs'
import { voiceOptions } from './voice-config.mjs'
import { ROOT } from './server.mjs'

export function selectSource(mode, files) {
  if (!['auto', 'custom', 'none'].includes(mode)) throw new Error('Choose a narration mode of auto, custom, or none.')
  if (mode === 'none') return { mode }
  if (files.length) return { mode: 'custom', path: files[0] }
  if (mode === 'custom') throw new Error('Custom narration requires assets/narration.wav or assets/narration.mp3.')
  return { mode: 'auto' }
}

async function optionalFile(file) {
  const info = await stat(file).catch(error => {
    if (error.code !== 'ENOENT') throw error
  })
  if (info && (!info.isFile() || info.size === 0)) throw new Error(`${file} must be a nonempty file.`)
  return info ? file : null
}

export async function synthesize(items, dir) {
  const inputs = join(dir, 'requests.json')
  await mkdir(dir, { recursive: true })
  await writeFile(inputs, JSON.stringify(items))
  execFileSync(process.env.VOICE_PYTHON || 'python3', [join(ROOT, 'scripts', 'edge-voice.py'), inputs, dir], { stdio: 'inherit' })
}

const letters = text => text.toLowerCase().replace(/[^\p{Letter}\p{Number}]/gu, '')

async function automaticVoice(dir, settings, voice) {
  await synthesize(NARRATION.map(cue => ({ ...settings, id: cue.id, text: cue.text })), dir)
  const cues = []
  for (const cue of NARRATION) {
    const file = join(dir, cue.id + '.mp3')
    const words = JSON.parse(await readFile(join(dir, cue.id + '.json'), 'utf8'))
    const first = words[0]
    const last = words.at(-1)
    const expectedEnding = letters(cue.text.split(' ').at(-1))
    if (!first || !last || !letters(last.text).endsWith(expectedEnding)) {
      throw new Error(`Missing final spoken word for ${cue.id}.`)
    }
    const raw = decodePcm(file)
    const activity = activeSpeech(raw)
    if (!activity || last.end > raw.length / SAMPLE_RATE + 0.06) throw new Error(`Incomplete Edge audio for ${cue.id}.`)
    const cropStart = Math.max(0, Math.min(first.start, activity.start) - 0.07)
    const cropEnd = Math.min(raw.length / SAMPLE_RATE, Math.max(last.end, activity.end) + 0.08)
    const spare = cue.end - cue.start - 0.04
    const tempo = Math.max(1, (cropEnd - cropStart) / spare)
    if (tempo > 1.08) throw new Error(`Cue ${cue.id} overflows its slot. Shorten the line or adjust the voice rate.`)
    const samples = tempo > 1 ? decodePcm(file, { tempo }) : raw
    const placed = samples.subarray(sampleAt(cropStart / tempo), sampleAt(cropEnd / tempo))
    const offset = sampleAt(cue.start)
    const rms = processVoice(placed, voice, offset, activity.rms)
    const start = cue.start + Math.max(0, (Math.min(first.start, activity.start) - cropStart) / tempo - 0.035)
    const spokenEnd = cue.start + (Math.max(last.end, activity.end) - cropStart) / tempo
    const end = Math.min(cue.end, spokenEnd + 0.13)
    if (spokenEnd > cue.end || cue.start + placed.length / SAMPLE_RATE > cue.end) throw new Error(`Speech placement overran ${cue.id}.`)
    cues.push({ ...cue, start, end, spokenEnd, rms, tempo, wordCount: words.length })
  }
  return cues
}

async function customVoice(path, voice) {
  const input = decodePcm(path)
  if (input.length > FILM_SAMPLES) {
    throw new Error('Custom narration exceeds 40 seconds. Export a shorter track to preserve the last words.')
  }
  const sidecar = await optionalFile(join(ROOT, 'assets', 'narration-timing.json'))
  const provided = sidecar ? JSON.parse(await readFile(sidecar, 'utf8')) : null
  if (provided && (typeof provided !== 'object' || Object.keys(provided).length !== NARRATION.length)) {
    throw new Error('Provide one custom timing entry per narration ID.')
  }
  const whole = activeSpeech(input)
  if (!whole || whole.end > DURATION - 0.035) throw new Error('Custom narration is silent or runs into the end of the film.')
  const rms = processVoice(input, voice, 0, whole.rms, 0.012)
  const cues = NARRATION.map((cue, i) => {
    const window = provided ? provided[cue.id] : cue
    const lower = i ? NARRATION[i - 1].start : 0
    if (!window || !Number.isFinite(window.start) || !Number.isFinite(window.end)
        || window.start < lower || window.end <= window.start || window.end > DURATION) {
      throw new Error(`Invalid custom narration timing for ${cue.id}.`)
    }
    const activity = activeSpeech(input, sampleAt(window.start), Math.min(input.length, sampleAt(window.end)))
    if (!activity || activity.end - activity.start < 0.22) throw new Error(`Missing custom speech for ${cue.id}. Align the file with narration-timed.json or supply assets/narration-timing.json.`)
    const start = Math.max(window.start, activity.start - 0.025)
    const end = Math.min(window.end, activity.end + 0.10)
    return { ...cue, start, end, spokenEnd: activity.end, rms }
  })
  if (cues.some((cue, i) => i && cue.start < cues[i - 1].end)) throw new Error('Custom caption timings overlap.')
  const windows = provided ? NARRATION.map(cue => provided[cue.id]) : NARRATION
  let cursor = 0
  for (const { start, end } of [...windows, { start: DURATION, end: DURATION }]) {
    const outside = activeSpeech(input, sampleAt(cursor + 0.06), Math.min(input.length, sampleAt(start - 0.06)))
    if (outside && outside.end - outside.start > 0.19 && outside.rms > whole.rms * 0.23) {
      throw new Error('Custom speech falls between cue windows. Adjust the cut or supply assets/narration-timing.json.')
    }
    cursor = end
  }
  return cues
}

export async function prepareSound(temp, env = process.env) {
  const mode = env.NARRATION_MODE || 'auto'
  const files = []
  if (mode === 'auto' || mode === 'custom') {
    for (const extension of ['wav', 'mp3']) {
      const file = await optionalFile(join(ROOT, 'assets', 'narration.' + extension))
      if (file) { files.push(file); break }
    }
  }
  const source = selectSource(mode, files)
  const settings = source.mode === 'auto' ? voiceOptions(env) : null
  const voice = source.mode === 'none' ? null : new Float32Array(FILM_SAMPLES)
  const cues = source.mode === 'auto' ? await automaticVoice(join(temp, 'edge'), settings, voice)
    : source.mode === 'custom' ? await customVoice(source.path, voice) : plannedCues
  const audio = join(temp, 'mix-reference.wav')
  const report = { requested: mode, source: source.mode, settings, cues }
  await Promise.all([
    writeFile(audio, mixSound(ambienceWav(), voice)),
    writeFile(join(temp, 'narration-report.json'), JSON.stringify(report, null, 2) + '\n'),
    writeFile(join(temp, 'subtitles.vtt'), webVtt(cues)),
    ...(voice ? [writeFile(join(temp, 'narration.wav'), wavBuffer(voice))] : [])
  ])
  return { audio, cues, hasVoice: !!voice }
}
