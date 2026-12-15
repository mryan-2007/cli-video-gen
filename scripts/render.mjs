import { spawn } from 'node:child_process'
import { mkdtemp, mkdir, rename, rm, stat, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { pipeline } from 'node:stream/promises'
import { chromium } from 'playwright'
import { ambienceWav } from './ambience.mjs'
import { formatFor, MOVIE, OUTPUT } from './formats.mjs'
import { ROOT, startServer } from './server.mjs'
import { DURATION, SHOTS } from '../src/engine/timeline.js'

const mode = process.argv[2] ?? 'preview'
const format = formatFor(mode)
const frameCount = DURATION * format.fps
const keyframes = new Map(SHOTS.map(({ id, still }, i) => [
  Math.round(still * format.fps), `${String(i + 1).padStart(2, '0')}-${id}.png`
]))

async function narrationPath() {
  const file = join(ROOT, 'assets', 'narration.wav')
  const info = await stat(file).catch(error => {
    if (error.code !== 'ENOENT') throw error
  })
  if (info && (!info.isFile() || info.size === 0)) throw new Error('assets/narration.wav must be a nonempty WAV file.')
  return info ? file : null
}

function encoder(format, file, ambience, voice) {
  const audio = voice ? [
    '-i', voice,
    '-filter_complex',
    '[1:a]volume=0.57[bed];[2:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.78[voice];[bed][voice]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:level=false:latency=true,apad[mix]',
    '-map', '0:v:0', '-map', '[mix]'
  ] : ['-map', '0:v:0', '-map', '1:a:0']
  return spawn('ffmpeg', [
    '-hide_banner', '-loglevel', 'warning', '-nostdin', '-y',
    '-f', 'image2pipe', '-framerate', String(format.fps), '-c:v', 'mjpeg', '-i', 'pipe:0',
    '-i', ambience, ...audio,
    '-vf', 'scale=in_range=full:out_range=limited:out_color_matrix=bt709,format=yuv420p,setsar=1',
    '-c:v', 'libx264', '-preset', 'fast', '-crf', String(format.crf), '-profile:v', 'high',
    '-level:v', format.level, '-color_range', 'tv', '-colorspace', 'bt709',
    '-color_trc', 'bt709', '-color_primaries', 'bt709',
    '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-ac', '2',
    '-t', String(DURATION), '-movflags', '+faststart', file
  ], { stdio: ['pipe', 'ignore', 'inherit'] })
}

async function* captureFrames(page, tempDir) {
  for (let frame = 0; frame < frameCount; frame++) {
    const pngName = keyframes.get(frame)
    const { jpeg, png } = await page.evaluate(({ time, still }) => {
      const canvas = document.querySelector('#film')
      window.renderFrame(time)
      return {
        jpeg: canvas.toDataURL('image/jpeg', 0.96).split(',')[1],
        png: still ? canvas.toDataURL('image/png').split(',')[1] : null
      }
    }, { time: frame / format.fps, still: Boolean(pngName) })
    if (png) await writeFile(join(tempDir, pngName), Buffer.from(png, 'base64'))
    if (frame % (format.fps * 5) === 0) console.log(`Rendering ${frame / format.fps}s / ${DURATION}s`)
    yield Buffer.from(jpeg, 'base64')
  }
}

await mkdir(OUTPUT, { recursive: true })
const temp = await mkdtemp(join(OUTPUT, '.render-'))
let browser
let server
let ffmpeg
try {
  const voice = await narrationPath()
  const ambience = join(temp, 'ambience.wav')
  await writeFile(ambience, ambienceWav())
  server = await startServer()
  browser = await chromium.launch({ headless: true })
  const page = await browser.newPage({
    viewport: { width: format.width, height: format.height },
    deviceScaleFactor: 1
  })
  page.on('pageerror', error => console.error(error))
  await page.goto(`${server.url}/?capture=1&scale=${format.scale}`)
  await page.waitForFunction(() => window.filmError || typeof window.renderFrame === 'function', undefined, { timeout: 30_000 })
  const issue = await page.evaluate(({ width, height }) => {
    const canvas = document.querySelector('#film')
    return window.filmError ?? (canvas.width === width && canvas.height === height ? null : 'Canvas size does not match the render mode.')
  }, format)
  if (issue) throw new Error(issue)

  const file = join(temp, 'film.mp4')
  ffmpeg = encoder(format, file, ambience, voice)
  const exit = new Promise((resolve, reject) => {
    ffmpeg.once('error', reject)
    ffmpeg.once('close', (code, signal) => {
      if (code === 0) resolve()
      else reject(new Error(`FFmpeg stopped with ${signal ?? `exit code ${code}`}.`))
    })
  })
  await Promise.all([pipeline(captureFrames(page, temp), ffmpeg.stdin), exit])
  const keyframeDir = join(OUTPUT, 'keyframes')
  await mkdir(keyframeDir, { recursive: true })
  for (const png of keyframes.values()) await rename(join(temp, png), join(keyframeDir, png))
  await rename(file, MOVIE)
  console.log(`Saved ${frameCount} frames and stereo audio to ${MOVIE}`)
} finally {
  if (ffmpeg && ffmpeg.exitCode === null && ffmpeg.signalCode === null) ffmpeg.kill()
  await Promise.allSettled([browser?.close(), server?.close()])
  await rm(temp, { recursive: true, force: true })
}
