const video = document.querySelector('#film')
const status = document.querySelector('#status')
const chapters = document.querySelector('#chapters')

function formatTime(seconds) {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
}

async function start() {
  const response = await fetch('/src/scenes/timeline.json')
  if (!response.ok) throw new Error('Timeline unavailable')
  const film = await response.json()
  for (const [suffix, label] of [['', '1080 × 1920 master'], ['-preview', '540 × 960 preview']]) {
    const base = `/output/${film.slug}${suffix}`
    const candidate = await fetch(`${base}.mp4`, { method: 'HEAD' })
    if (!candidate.ok) continue
    video.src = `${base}.mp4`
    document.querySelector('#download-video').href = video.src
    document.querySelector('#download-subtitles').href = `${base}.srt`
    document.querySelector('#downloads').hidden = false
    status.textContent = `${label} · 1:30 · 30 fps`
    break
  }
  if (!video.hasAttribute('src')) {
    status.textContent = 'Render the preview or master to play the film.'
    return
  }
  const buttons = film.chapters.map(([at, name]) => {
    const button = document.createElement('button')
    button.type = 'button'
    const time = document.createElement('span')
    time.textContent = formatTime(at)
    const title = document.createElement('span')
    title.textContent = name
    button.append(time, title)
    button.addEventListener('click', () => {
      video.currentTime = at
      update()
    })
    chapters.append(button)
    return button
  })
  function update() {
    const current = film.chapters.findLastIndex(([at]) => video.currentTime >= at)
    for (const [index, button] of buttons.entries()) {
      if (index === current) button.setAttribute('aria-current', 'true')
      else button.removeAttribute('aria-current')
    }
  }
  video.addEventListener('timeupdate', update)
  video.addEventListener('error', () => { status.textContent = 'The video could not be decoded.' })
  update()
}

start().catch(() => { status.textContent = 'The preview could not load. Start the local preview server.' })
