import { courtyard } from './courtyard.js'
import { epilogue } from './epilogue.js'
import { wetCourtyard } from './rain.js'
import { streets } from './streets.js'

export async function buildFilmScenes(scale) {
  const ornament = new Image()
  ornament.src = new URL('../../assets/ornament.svg', import.meta.url)
  await ornament.decode()
  const wet = wetCourtyard(scale)
  return {
    courtyard: courtyard(scale),
    streets: streets(scale),
    rain: wet,
    apology: wet,
    epilogue: epilogue(scale, ornament)
  }
}
