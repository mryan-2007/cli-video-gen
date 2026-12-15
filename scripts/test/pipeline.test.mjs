import assert from 'node:assert/strict'
import { once } from 'node:events'
import { readFile } from 'node:fs/promises'
import { Writable } from 'node:stream'
import test from 'node:test'
import { ambienceWav } from '../ambience.mjs'
import { activeSpeech, FILM_SAMPLES, mixSound, processVoice, sampleAt, wavBuffer } from '../audio.mjs'
import { formatFor } from '../formats.mjs'
import { frameReceiver } from '../frame-stream.mjs'
import { selectSource } from '../narration.mjs'
import { checkMotion, correlation, THUMBNAIL_PIXELS } from '../quality.mjs'
import { startServer } from '../server.mjs'
import { voiceOptions } from '../voice-config.mjs'
import { easedTravel } from '../../src/engine/math.js'
import { activeCue, plannedCues, webVtt } from '../../src/engine/subtitles.js'
import { DURATION, NARRATION, QUOTE, SHOTS, sampleTimeline } from '../../src/engine/timeline.js'

test('shot boundaries, dissolve tails, clock and selected specifications agree', () => {
  for (const shot of SHOTS) {
    assert.equal(sampleTimeline(shot.start).shot, shot)
    assert.equal(sampleTimeline(shot.still).primary, shot)
  }
  const rain = sampleTimeline(14.81)
  assert.equal(rain.primary.id, 'streets')
  assert.equal(rain.secondary.id, 'rain')
  assert(rain.blend > 0 && rain.blend < sampleTimeline(15.4).blend)
  assert.equal(sampleTimeline(16.1).primary.id, 'rain')
  assert.equal(sampleTimeline(23).secondary, null)
  assert.equal(sampleTimeline(DURATION + 1).time, DURATION)
  assert.equal(DURATION * formatFor('preview').fps, 1200)
  assert.equal(DURATION * formatFor('final').fps, 2400)
  let last = 0
  for (let frame = 0; frame <= 600; frame++) {
    const position = easedTravel(-0.65, 9.65, frame / 60)
    assert(position >= last)
    last = position
  }
  assert.equal(easedTravel(0, 1, 0), 0)
  assert.equal(easedTravel(0, 1, 1), 1)
})

test('paste-ready script matches the timed narration and readable subtitle plan', async () => {
  const plain = await readFile(new URL('../../narration.txt', import.meta.url), 'utf8')
  assert.deepEqual(plain.trim().split(/\n\s*\n/), NARRATION.map(cue => cue.text))
  assert.equal(NARRATION.at(-1).text, QUOTE)
  for (const [i, cue] of NARRATION.entries()) {
    assert(cue.start >= (NARRATION[i - 1]?.end ?? 0))
    assert(cue.end < DURATION)
    assert(cue.text.length / (cue.end - cue.start) <= 26)
  }
  assert.equal(activeCue(plannedCues, 2).id, 'question')
  assert.equal(activeCue(plannedCues, 36), undefined)
  assert.match(webVtt(plannedCues), /00:00:32\.150 --> 00:00:39\.460/)
})

test('custom has precedence and explicit custom never falls back to a voice', () => {
  assert.deepEqual(selectSource('auto', ['voice.wav', 'voice.mp3']), { mode: 'custom', path: 'voice.wav' })
  assert.deepEqual(selectSource('custom', ['voice.mp3']), { mode: 'custom', path: 'voice.mp3' })
  assert.deepEqual(selectSource('auto', []), { mode: 'auto' })
  assert.deepEqual(selectSource('none', ['voice.wav']), { mode: 'none' })
  assert.throws(() => selectSource('custom', []), /Custom narration requires/)
  assert.throws(() => voiceOptions({ NARRATION_VOICE: 'unsupported voice' }))
  assert.equal(voiceOptions({ NARRATION_RATE: '-8%', NARRATION_PITCH: '+2Hz' }).rate, '-8%')
})

test('the byte stream accepts exactly one full ordered RGBA frame per request', async t => {
  const rx = frameReceiver(2, 2)
  const parts = []
  const output = new Writable({
    write(chunk, encoding, callback) { parts.push(chunk); callback() }
  })
  rx.connect(output)
  const server = await startServer(0, rx)
  t.after(() => server.close())
  const send = (frame, size) => fetch(server.url + rx.route, {
    method: 'POST', headers: { 'X-Frame': String(frame) }, body: new Uint8Array(size).fill(frame)
  })
  assert.equal((await fetch(server.url + '/narration-timed.json')).status, 200)
  assert.equal((await send(0, 16)).status, 204)
  assert.equal((await send(1, 16)).status, 204)
  assert.equal((await send(2, 15)).status, 400)
  assert.equal((await send(0, 16)).status, 400)
  assert.equal(rx.count, 2)
  assert.equal(parts[1][15], 1)
  output.end()
  await once(output, 'finish')
})

test('speech detection, gain, ducking and soundtrack length use the sample clock', () => {
  const wave = new Int16Array(sampleAt(1))
  const start = sampleAt(0.2)
  const end = sampleAt(0.7)
  for (let i = start; i < end; i++) wave[i] = Math.round(Math.sin(i * 0.038) * 8000)
  const activity = activeSpeech(wave)
  assert.equal(activity.start, 0.2)
  assert.equal(activity.end, 0.7)
  const speech = new Float32Array(FILM_SAMPLES)
  const offset = sampleAt(16)
  processVoice(wave, speech, offset, activity.rms)
  const ambience = ambienceWav()
  const mix = mixSound(ambience, speech)
  const stem = wavBuffer(speech)
  assert.equal(mix.readUInt32LE(40), FILM_SAMPLES * 4)
  assert.equal(stem.readUInt32LE(40), FILM_SAMPLES * 2)
  const mixed = new Int16Array(mix.buffer, mix.byteOffset + 44, FILM_SAMPLES * 2)
  const synthetic = new Int16Array(stem.buffer, stem.byteOffset + 44, FILM_SAMPLES)
  const mono = new Int16Array(FILM_SAMPLES)
  for (let i = 0; i < mono.length; i++) mono[i] = (mixed[i * 2] + mixed[i * 2 + 1]) / 2
  assert(correlation(mono, synthetic, offset, offset + wave.length) > 0.90)
  const bedSample = offset - 1000
  assert.equal(mix.readInt16LE(44 + bedSample * 4), Math.round(ambience.readInt16LE(44 + bedSample * 4) * 0.84 * 32767 / 32768))
})

test('motion QA allows the quotation hold and rejects a repeated street frame run', () => {
  const fps = 8
  const frames = fps * DURATION
  const bytes = Buffer.alloc(frames * THUMBNAIL_PIXELS)
  for (let i = 0; i < frames; i++) {
    const moving = Math.min(i, fps * 31)
    for (let j = 0; j < THUMBNAIL_PIXELS; j++) {
      bytes[i * THUMBNAIL_PIXELS + j] = 75 + Math.floor(31 * Math.sin(j * 0.01 + moving * 0.17))
    }
  }
  const report = checkMotion(bytes, fps)
  assert(report.shots.at(-1).quiet > 0)
  const freeze = 13 * fps
  for (let i = 1; i < 5; i++) {
    bytes.copy(bytes, (freeze + i) * THUMBNAIL_PIXELS, freeze * THUMBNAIL_PIXELS, (freeze + 1) * THUMBNAIL_PIXELS)
  }
  assert.throws(() => checkMotion(bytes, fps), /Possible visual hold|Repeated frame/)
})
