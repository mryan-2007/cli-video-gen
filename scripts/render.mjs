import { spawn } from 'node:child_process'
import { mkdtemp, mkdir, rename, rm, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { chromium } from 'playwright'
import { formatFor, MOVIE, OUTPUT } from './formats.mjs'
import { frameReceiver } from './frame-stream.mjs'
import { prepareSound } from './narration.mjs'
import { startServer } from './server.mjs'
import { inspectBrowser, INSPECTION_TIMES, openCapture } from './browser-qa.mjs'
import { DURATION } from '../src/engine/timeline.js'

const mode = process.argv[2] ?? 'preview'
const format = formatFor(mode)
const frameCount = DURATION * format.fps
const keyframes = new Map(INSPECTION_TIMES.map(([time, label]) => [
  Math.round(time * format.fps), `${time.toFixed(2).padStart(5, '0')}-${label}.png`
]))

function encoder(format, file, audio) {
  return spawn('ffmpeg', [
    '-hide_banner', '-loglevel', 'warning', '-xerror', '-nostdin', '-y',
    '-f', 'rawvideo', '-pixel_format', 'rgba', '-video_size', `${format.width}x${format.height}`,
    '-framerate', String(format.fps), '-i', 'pipe:0', '-i', audio,
    '-map', '0:v:0', '-map', '1:a:0', '-fps_mode', 'passthrough',
    '-vf', 'scale=in_range=full:out_range=limited:out_color_matrix=bt709,format=yuv420p,setsar=1',
    '-c:v', 'libx264', '-preset', format.preset, '-crf', String(format.crf), '-profile:v', 'high',
    '-level:v', format.level, '-maxrate', format.maxrate, '-bufsize', format.bufsize,
    '-g', String(format.fps * 2), '-color_range', 'tv', '-colorspace', 'bt709',
    '-color_trc', 'bt709', '-color_primaries', 'bt709',
    '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', '-movflags', '+faststart', file
  ], { stdio: ['pipe', 'ignore', 'inherit'] })
}

async function captureFrames(page, receiver, temp, cues) {
  await page.evaluate(cues => { window.captureCues = cues }, cues)
  for (let frame = 0; frame < frameCount; frame++) {
    const pngName = keyframes.get(frame)
    const png = await page.evaluate(async ({ frame, fps, route, still }) => {
      const canvas = document.querySelector('#film')
      window.renderFrame(frame / fps, window.captureCues)
      // getImageData flushes all canvas work. Sending one body at a time makes the encoder the backpressure boundary.
      const pixels = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data
      const response = await fetch(route, { method: 'POST', headers: { 'X-Frame': String(frame) }, body: pixels })
      if (!response.ok) throw new Error(`Rejected frame ${frame}: HTTP ${response.status} ${await response.text()}`)
      return still ? canvas.toDataURL('image/png').split(',')[1] : null
    }, { frame, fps: format.fps, route: receiver.route, still: Boolean(pngName) })
    if (png) await writeFile(join(temp, pngName), Buffer.from(png, 'base64'))
    if (frame % (format.fps * 5) === 0) console.log(`Rendering ${frame / format.fps}s / ${DURATION}s`)
  }
}

await mkdir(OUTPUT, { recursive: true })
const temp = await mkdtemp(join(OUTPUT, '.render-'))
let browser
let server
let ffmpeg
try {
  const { audio, cues, hasVoice } = await prepareSound(temp)
  const receiver = frameReceiver(format.width, format.height)
  server = await startServer(0, receiver)
  browser = await chromium.launch({ headless: true })
  const browserReport = await inspectBrowser(browser, server.url, cues).catch(error => ({ failures: [error.stack] }))
  await writeFile(join(OUTPUT, 'browser-qa.json'), JSON.stringify(browserReport, null, 2) + '\n')
  if (browserReport.failures.length) throw new Error(browserReport.failures.join('\n'))
  const page = await openCapture(browser, server.url, format.scale)
  const file = join(temp, 'film.mp4')
  ffmpeg = encoder(format, file, audio)
  ffmpeg.stdin.on('error', error => console.error(error))
  receiver.connect(ffmpeg.stdin)
  const exit = new Promise((resolve, reject) => {
    ffmpeg.once('error', reject)
    ffmpeg.once('close', (code, signal) => {
      if (code === 0) resolve()
      else reject(new Error(`FFmpeg stopped with ${signal ?? `exit code ${code}`}.`))
    })
  })
  await Promise.all([exit, captureFrames(page, receiver, temp, cues).then(() => ffmpeg.stdin.end())])
  if (receiver.count !== frameCount) throw new Error(`Only received ${receiver.count} of ${frameCount} frames.`)
  const keyframeDir = join(OUTPUT, 'keyframes')
  await rm(keyframeDir, { recursive: true, force: true })
  await mkdir(keyframeDir, { recursive: true })
  for (const png of keyframes.values()) await rename(join(temp, png), join(keyframeDir, png))
  for (const name of ['mix-reference.wav', 'subtitles.vtt', 'narration-report.json']) {
    await rename(join(temp, name), join(OUTPUT, name))
  }
  const narration = join(OUTPUT, 'narration.wav')
  if (hasVoice) await rename(join(temp, 'narration.wav'), narration)
  else await rm(narration, { force: true })
  await rename(file, MOVIE)
  console.log(`Saved ${receiver.count} verified frame payloads and stereo audio to ${MOVIE}`)
} finally {
  if (ffmpeg && ffmpeg.exitCode === null && ffmpeg.signalCode === null) ffmpeg.kill()
  await Promise.allSettled([browser?.close(), server?.close()])
  await rm(temp, { recursive: true, force: true })
}
