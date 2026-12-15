import { createFilm } from './engine/film.js'
import { clamp } from './engine/math.js'
import { plannedCues } from './engine/subtitles.js'
import { DURATION } from './engine/timeline.js'

const params = new URLSearchParams(location.search)
const capture = params.get('capture') === '1'
const canvas = document.querySelector('#film')
const status = document.querySelector('#status')

async function start() {
  if (capture) {
    document.documentElement.classList.add('capture')
    if (params.get('scale') === '2') {
      canvas.width = 1080
      canvas.height = 1920
    }
  }

  const { renderFrame, inspectCaption } = await createFilm(canvas, { readback: capture, grain: params.get('grain') !== '0' })
  renderFrame(0)
  window.renderFrame = renderFrame
  window.inspectCaption = inspectCaption
  if (capture) return

  const play = document.querySelector('#play')
  const seek = document.querySelector('#seek')
  const clock = document.querySelector('#clock')
  const sound = document.querySelector('#sound')
  const ambience = new Audio('./audio/ambience.wav')
  const voice = new Audio()
  let hasVoice = false
  let subtitles = plannedCues
  let muted = false
  let seconds = 0
  let anchor = 0
  let lastFrame = -1
  let animation = 0
  let playing = false
  seek.max = DURATION
  play.disabled = seek.disabled = false

  async function loadVoice() {
    for (const extension of ['wav', 'mp3']) {
      const source = `./assets/narration.${extension}`
      const response = await fetch(source, { method: 'HEAD' })
      if (response.ok) return source
    }
    return null
  }

  loadVoice().then(async source => {
    if (!source) return
    voice.src = source
    hasVoice = true
    voice.volume = 0.78
    voice.muted = muted
    ambience.volume = 0.57
    if (playing) {
      voice.currentTime = seconds
      voice.play().catch(() => {})
    }
    const timing = await fetch('./assets/narration-timing.json')
    if (timing.ok) {
      const windows = await timing.json()
      subtitles = plannedCues.map(cue => ({ ...cue, ...windows[cue.id], text: cue.text }))
    }
  }).catch(() => {})

  function display(time) {
    renderFrame(time, subtitles)
    seek.value = time
    clock.value = `0:${String(Math.floor(time)).padStart(2, '0')} / 0:${DURATION}`
  }

  function syncAudio(force = false) {
    for (const track of hasVoice ? [ambience, voice] : [ambience]) {
      if (force || (Math.abs(track.currentTime - seconds) > 0.24 && track.readyState > 1)) {
        track.currentTime = Number.isFinite(track.duration) ? Math.min(seconds, track.duration) : seconds
      }
    }
  }

  function pause() {
    playing = false
    cancelAnimationFrame(animation)
    play.textContent = 'Play'
    ambience.pause()
    voice.pause()
  }

  function tick(now) {
    if (!playing) return
    seconds = clamp((now - anchor) / 1000, 0, DURATION)
    const frame = Math.floor(seconds * 30)
    if (frame !== lastFrame) {
      lastFrame = frame
      display(seconds)
    }
    if (seconds >= DURATION) pause()
    else {
      syncAudio()
      animation = requestAnimationFrame(tick)
    }
  }

  play.addEventListener('click', () => {
    if (playing) return pause()
    if (seconds >= DURATION) seconds = 0
    anchor = performance.now() - seconds * 1000
    lastFrame = -1
    playing = true
    play.textContent = 'Pause'
    syncAudio(true)
    ambience.play().catch(() => {})
    if (hasVoice) voice.play().catch(() => {})
    animation = requestAnimationFrame(tick)
  })

  seek.addEventListener('input', () => {
    seconds = Number(seek.value)
    anchor = performance.now() - seconds * 1000
    syncAudio(true)
    display(seconds)
  })

  sound.addEventListener('click', () => {
    muted = !muted
    ambience.muted = voice.muted = muted
    sound.textContent = muted ? 'Unmute' : 'Mute'
    sound.setAttribute('aria-pressed', String(muted))
  })
}

start().catch(error => {
  window.filmError = error.stack ?? String(error)
  status.hidden = false
  status.textContent = 'The preview could not load. Open it through the Node preview server.'
  console.error(error)
})
