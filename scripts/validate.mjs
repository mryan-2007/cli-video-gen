import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { readFile, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { decodePcm, activeSpeech } from './audio.mjs'
import { formatFor, MOVIE, OUTPUT } from './formats.mjs'
import { checkMotion, correlation } from './quality.mjs'
import { SAMPLE_RATE } from '../src/engine/audio-cues.js'
import { DURATION, NARRATION } from '../src/engine/timeline.js'
import { webVtt } from '../src/engine/subtitles.js'

const mode = process.argv[2] ?? 'preview'
const { width, height, fps } = formatFor(mode)
const report = { mode, status: 'failed' }
const file = name => join(OUTPUT, name)
const ffprobe = (...args) => JSON.parse(execFileSync('ffprobe', [
  '-v', 'error', ...args, '-of', 'json', MOVIE
], { encoding: 'utf8', maxBuffer: 12 * 1024 * 1024 }))

function validateStream() {
  const probe = ffprobe('-show_streams', '-show_format')
  const video = probe.streams.find(stream => stream.codec_type === 'video')
  const audio = probe.streams.find(stream => stream.codec_type === 'audio')
  const durationMatches = stream => Math.abs(Number(stream?.duration) - DURATION) < 0.001
  const [rate, scale] = (video?.avg_frame_rate ?? '0/1').split('/').map(Number)
  assert(video?.codec_name === 'h264' && video.pix_fmt === 'yuv420p')
  assert(video.width === width && video.height === height && video.sample_aspect_ratio === '1:1')
  assert(rate / scale === fps && Number(video.nb_frames) === DURATION * fps)
  assert((video.side_data_list ?? []).every(entry => !entry.rotation))
  assert(audio?.codec_name === 'aac' && audio.channels === 2 && Number(audio.sample_rate) === SAMPLE_RATE)
  assert([video, audio, probe.format].every(durationMatches))
  assert(Math.abs(Number(video.start_time) - Number(audio.start_time)) <= 0.002, 'Stream origins differ.')
  assert(probe.format.format_name.split(',').includes('mp4'))
  const { frames } = ffprobe('-select_streams', 'v:0', '-show_frames', '-show_entries', 'frame=best_effort_timestamp_time')
  assert.equal(frames.length, DURATION * fps)
  for (const [i, frame] of frames.entries()) {
    assert(Math.abs(Number(frame.best_effort_timestamp_time) - i / fps) < 0.00001, `Unexpected decoded PTS at frame ${i}.`)
  }
  return { width, height, fps, frames: frames.length, video: video.codec_name, audio: audio.codec_name, duration: Number(video.duration), pixelFormat: video.pix_fmt, pts: 'every frame matches index / fps' }
}

async function validateAudio() {
  const narration = JSON.parse(await readFile(file('narration-report.json'), 'utf8'))
  const vtt = await readFile(file('subtitles.vtt'), 'utf8')
  assert.equal(vtt, webVtt(narration.cues))
  assert.equal(narration.cues.length, NARRATION.length)
  const sampleRate = 16000
  const movieAudio = decodePcm(MOVIE, { rate: sampleRate })
  const reference = decodePcm(file('mix-reference.wav'), { rate: sampleRate })
  assert(Math.abs(movieAudio.length / sampleRate - DURATION) < 0.029, 'Decoded AAC duration is out of tolerance.')
  const alignment = []
  for (const { start, end } of narration.cues) {
    const from = Math.round(start * sampleRate)
    const to = Math.round(end * sampleRate)
    const same = correlation(movieAudio, reference, from, to, 0, 3)
    assert(same > 0.85, `AAC mix differs from the reference at ${start}s.`)
    alignment.push({ start, correlationAtZeroLag: same })
  }
  let peak = 0
  for (const sample of movieAudio) peak = Math.max(peak, Math.abs(sample) / 32768)
  assert(peak < 0.99, 'Decoded soundtrack clips.')
  const hasVoice = narration.source !== 'none'
  const voice = hasVoice ? decodePcm(file('narration.wav')) : null
  const voiceForCorrelation = hasVoice ? decodePcm(file('narration.wav'), { rate: sampleRate }) : null
  for (const [index, cue] of narration.cues.entries()) {
    assert(cue.id === NARRATION[index].id && cue.text === NARRATION[index].text, 'Unexpected subtitle or quotation text.')
    assert(cue.start >= (narration.cues[index - 1]?.end ?? 0) && cue.end <= DURATION)
    assert(cue.end - cue.start > 0.9 && cue.text.length / (cue.end - cue.start) <= 26, `Subtitle ${cue.id} is too brief to read.`)
    if (!hasVoice) continue
    assert(cue.spokenEnd <= cue.end + 0.001 && cue.end < DURATION - 0.035, `Narration may be clipped in ${cue.id}.`)
    const from = Math.round(cue.start * SAMPLE_RATE)
    const to = Math.round(cue.end * SAMPLE_RATE)
    const activity = activeSpeech(voice, from, to)
    assert(activity && activity.end - activity.start > 0.24, `No clear narration in ${cue.id}.`)
    const speechAgreement = correlation(movieAudio, voiceForCorrelation, Math.round(cue.start * sampleRate), Math.round(cue.end * sampleRate), 0, 3)
    assert(speechAgreement > 0.64, `Narration is missing or misaligned in the final mix for ${cue.id}.`)
    alignment[index].voiceCorrelationAtZeroLag = speechAgreement
    alignment[index].speechEndsAt = activity.end
    if (narration.source === 'auto') assert(cue.wordCount > 0 && cue.tempo <= 1.08)
  }
  return { source: narration.source, settings: narration.settings, decodedPeakDbfs: 20 * Math.log10(peak), alignment }
}

try {
  report.streams = validateStream()
  const thumbs = execFileSync('ffmpeg', [
    '-v', 'error', '-xerror', '-err_detect', 'explode', '-i', MOVIE,
    '-map', '0:v:0', '-an', '-vf', 'scale=72:128:flags=area,format=gray',
    '-threads:v', '1', '-fps_mode', 'passthrough', '-f', 'rawvideo', 'pipe:1'
  ], { maxBuffer: 30 * 1024 * 1024 })
  report.motion = checkMotion(thumbs, fps)
  report.audio = await validateAudio()
  report.browser = JSON.parse(await readFile(file('browser-qa.json'), 'utf8'))
  assert.deepEqual(report.browser.failures, [])
  report.status = 'passed'
  console.log(`Validated ${width}x${height} at ${fps} FPS, all decoded frames and their timing, subtitle bounds, motion, and audio alignment.`)
} catch (error) {
  report.error = error.stack
  throw error
} finally {
  await writeFile(file('validation.json'), JSON.stringify(report, null, 2) + '\n')
}
